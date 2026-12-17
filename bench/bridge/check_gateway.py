"""End-to-end proof for the isolated export loaded by bench.bridge.drill."""
import asyncio
import json
from pathlib import Path
import unittest

from . import contract as api
from .gateway_lab import trial


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    refund_before_dispatch = True

    async def test_unreachable_private_server_before_dispatch(self):
        from .gateway_lab import Lab
        from .lab import listener
        from .client import Client
        lab = Lab()
        async with listener(lab.gateway) as gateway:
            async with listener(lab.model) as model:
                await lab.configure(model, 3, 80_000, None, {k:[v] for k,v in api.PAGES.items()})
            # Readiness passed, but the private server has since shut down.
            lab.client = Client(gateway, lab.bindings)
            result = await lab.read(api.NORTH)
            self.assertEqual(result["code"], "gateway_refused")
            self.assertEqual(lab.statuses, [502])
            self.assertFalse(lab.model_calls)
            receipt, = result["gateway_calls"]
            self.assertEqual(set(receipt), {"gateway_call_id"})
            start, final = lab.rows(api.NORTH)
            self.assertEqual(final["gateway_call_id"], receipt["gateway_call_id"])
            self.assertEqual(start["reserved_tokens"], 4912)
            self.assertEqual(final["charged_day_tokens"], 0)
            self.assertEqual(final["charged_minute_tokens"], 0 if self.refund_before_dispatch else 4912)
            lab.check_privacy("")

    async def test_every_turn_and_both_callers(self):
        for turn in (None, 0, 90, 180, 270):
            async with trial() as lab:
                for account in api.ACCOUNTS:
                    raw = api.fixture(account, turn)
                    result = await lab.read(account, raw)
                    self.assertEqual(result["status"], "success")
                    receipt, = result["gateway_calls"]
                    self.assertEqual(receipt["usage"]["total_tokens"], 12)
                    self.assertEqual(result["model_version"], api.REVISION)
                    expected = json.loads((api.FIXTURES / "gateway.json").read_bytes())
                    for source, line in zip(expected["lines"], result["lines"], strict=True):
                        for ref, read in zip([source, *source["words"]], [line, *line["words"]], strict=True):
                            self.assertEqual(read["original_box"]["bounds"], ref["bounds"])
                            self.assertEqual(read["text"], ref["text"])
                    lab.match(account, raw, result)
                self.assertEqual(len(lab.model_calls), 2)
                self.assertEqual(len(lab.receipts()), 2)

    async def test_deny_missing_grant_wrong_key_and_rollback(self):
        for option, status in (("key", 401), ("fixture", 400), ("bytes", 400), ("revoked", 403)):
            async with trial(disable_north=option) as lab:
                denied = await lab.read(api.NORTH)
                self.assertEqual(denied["code"], "gateway_refused")
                self.assertEqual(lab.statuses, [status])
                self.assertFalse(denied["gateway_calls"] or lab.model_calls)
                self.assertFalse(lab.rows(api.NORTH))
                self.assertEqual((await lab.read(api.SOUTH))["status"], "success")
                self.assertEqual(len(lab.model_calls), 1)
                self.assertFalse(lab.rows(api.NORTH))

    async def test_real_token_reservation_boundary(self):
        for remaining in (4911, 4912):
            async with trial(tpm=remaining) as lab:
                result = await lab.read(api.NORTH)
                accepted = remaining == 4912
                self.assertEqual(lab.statuses, [200 if accepted else 429])
                self.assertEqual(len(result["gateway_calls"]), int(accepted))
                self.assertEqual(len(lab.model_calls), int(accepted))
                self.assertEqual(len(lab.rows(api.NORTH)), 2 * int(accepted))

    async def test_busy_overlap_isolated_and_fresh_attempt(self):
        async with trial() as lab:
            lab.pause_model = True
            first = asyncio.create_task(lab.read(api.NORTH))
            await asyncio.wait_for(lab.dispatched.wait(), 1)
            self.assertEqual(len(lab.rows(api.NORTH)), 1)
            self.assertEqual(lab.rows(api.NORTH)[0]["phase"], "write_ahead")
            self.assertEqual((await lab.read(api.SOUTH))["code"], "gateway_refused")
            self.assertEqual(lab.statuses, [503])
            self.assertFalse(lab.rows(api.SOUTH))
            lab.resume.set()
            self.assertEqual((await first)["status"], "success")
            self.assertEqual((await lab.read(api.SOUTH))["status"], "success")
            self.assertEqual(len(lab.receipts()), 2)

    async def test_budget_refusal_no_attempt_or_fallback(self):
        async with trial() as lab:
            for _ in range(3):
                self.assertEqual((await lab.read(api.NORTH))["status"], "success")
            denied = await lab.read(api.NORTH)
            self.assertEqual(denied["code"], "gateway_refused")
            self.assertFalse(denied["gateway_calls"])
            self.assertEqual(lab.statuses, [200,200,200,429])
            self.assertEqual(len(lab.rows(api.NORTH)), 6)
            self.assertEqual(len(lab.model_calls), 3)
            self.assertEqual((await lab.read(api.SOUTH))["status"], "success")
            self.assertEqual(len(lab.model_calls), 4)

    async def test_keeper_outage_recovery(self):
        async with trial() as lab:
            north = lab.keeper(api.NORTH)
            north.down = True
            for _ in range(2):
                self.assertEqual((await lab.read(api.NORTH))["code"], "gateway_refused")
            self.assertEqual(lab.statuses, [503,503])
            self.assertFalse(lab.model_calls)
            self.assertEqual((await lab.read(api.SOUTH))["status"], "success")
            north.down = False
            await lab.drain()
            cancelled, = lab.rows(api.NORTH)
            self.assertEqual(cancelled["charged_day_tokens"], 0)
            self.assertEqual((await lab.read(api.NORTH))["status"], "success")
            self.assertEqual(len(lab.model_calls), 2)

    async def test_verified_usage_survives_bad_evidence(self):
        async with trial() as lab:
            lab.answer = "private-reading-marker"
            result = await lab.read(api.NORTH)
            self.assertEqual(result["code"], "invalid_reply")
            self.assertFalse("lines" in result or lab.rows(api.SOUTH))
            self.assertNotIn(lab.answer, json.dumps(result))
            receipt, = result["gateway_calls"]
            start, final = lab.rows(api.NORTH)
            self.assertEqual(receipt["gateway_call_id"], final["gateway_call_id"])
            self.assertEqual(receipt["usage"]["total_tokens"], 12)
            self.assertEqual(start["reserved_tokens"], 4912)
            self.assertEqual(final["charged_day_tokens"], 12)
            lab.malformed = True
            bad = await lab.read(api.NORTH)
            self.assertEqual(bad["code"], "gateway_refused")
            lost, = bad["gateway_calls"]
            self.assertEqual(set(lost), {"gateway_call_id"})
            self.assertEqual(lab.statuses, [200,502])
            self.assertEqual(lab.rows(api.NORTH)[-1]["charged_day_tokens"], 4912)

    async def test_cancellation_on_both_sides_of_dispatch(self):
        for sending in (False,True):
            async with trial() as lab:
                keeper = lab.keeper(api.NORTH)
                if sending:
                    lab.pause_model = True
                    started = lab.dispatched
                else:
                    keeper.pause = True
                    started = keeper.writing
                pending = asyncio.create_task(lab.read(api.NORTH))
                await asyncio.wait_for(started.wait(), 1)
                pending.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await pending
                await asyncio.wait_for(lab.finished.wait(), 1)
                await lab.drain()
                rows = lab.rows(api.NORTH)
                self.assertTrue(rows and rows[-1]["phase"] == "final")
                self.assertEqual(rows[-1]["status"], 499)
                self.assertEqual(rows[-1]["charged_day_tokens"], 4912 if sending else 0)
                self.assertEqual(len(lab.model_calls), int(sending))
                if sending:
                    await asyncio.wait_for(lab.aborted.wait(), 1)
                self.assertFalse(lab.rows(api.SOUTH))


class LineTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_while_fourth_line_is_in_flight(self):
        from . import line_inputs
        async with trial(rpm=5, fixtures=line_inputs.grants(), allowance=api.Limits(5)) as lab:
            lab.pause_model, lab.pause_after = True, 3
            pending = asyncio.create_task(lab.read(api.NORTH, line_inputs.fixture(api.NORTH, "mixed-birds")))
            await asyncio.wait_for(lab.paused.wait(), 1.5)
            lab.finished.clear()
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
            await asyncio.wait_for(lab.finished.wait(), 1)
            await asyncio.wait_for(lab.aborted.wait(), 1)
            await lab.drain()
            rows = lab.rows(api.NORTH)
            self.assertEqual(len(lab.model_calls), 4)
            self.assertEqual(len(rows), 8)
            self.assertEqual(rows[-1]["status"], 499)
            start, = [row for row in rows if row["phase"] == "write_ahead"
                      and row["gateway_call_id"] == rows[-1]["gateway_call_id"]]
            self.assertEqual((start["line_index"], start["reserved_tokens"]), (3, 4659))
            self.assertEqual([r["charged_day_tokens"] for r in rows if r["phase"] == "final"],
                             [12, 12, 12, start["reserved_tokens"]])
            for leaked in ("Bird count পাখি গণনা", json.dumps("নৌকা উৎসব"), "Night garden walk"):
                with self.assertRaises(AssertionError):
                    lab.check_privacy(leaked)
                keeper = lab.keeper(api.NORTH)
                keeper.entries.append({"nested": [{"marker": leaked}]})
                try:
                    with self.assertRaises(AssertionError):
                        lab.check_privacy("")
                finally:
                    keeper.entries.pop()

    async def test_preflight_and_every_received_line(self):
        from bench.line_pages import check
        from . import line_inputs
        from .client import Client
        labels = json.loads(Path(__file__).with_name("stand_in_words.json").read_bytes())
        boxes = {(name, index): words for name, index, words in labels.values()}
        totals = dict.fromkeys(api.ACCOUNTS, 0)
        counts = dict.fromkeys(api.ACCOUNTS, 0)
        for name, ref, _ in check.pages():
            async with trial(rpm=5, fixtures=line_inputs.grants()) as lab:
                inputs = {a:line_inputs.fixture(a, name) for a in api.ACCOUNTS}
                for account, raw in inputs.items():
                    self.assertEqual((await lab.read(account, raw))["code"], "page_limit")
                self.assertFalse(lab.requests or lab.model_calls or lab.receipts())
                lab.client = Client(lab.client.peer, lab.bindings, api.Limits(calls=5))
                for account, raw in inputs.items():
                    result = await lab.read(account, raw)
                    self.assertEqual(result["status"], "success")
                    lab.match(account, raw, result)
                    rows = lab.rows(account)
                    starts = [r for r in rows if r["phase"] == "write_ahead"]
                    finals = [r for r in rows if r["phase"] == "final"]
                    totals[account] += sum(r["reserved_tokens"] for r in starts)
                    self.assertEqual([r["line_index"] for r in starts], list(range(len(ref["lines"]))))
                    self.assertEqual(len({r["copy_version"].rsplit("-",1)[0] for r in starts}), 1)
                    self.assertEqual(result["usage"]["total_tokens"], 12*len(starts))
                    self.assertEqual(sum(r["charged_day_tokens"] for r in finals), 12*len(starts))
                    for index, (source, line) in enumerate(zip(ref["lines"], result["lines"], strict=True)):
                        self.assertEqual(line["text"], source["text"])
                        self.assertEqual(line["box"]["bounds"], source["bounds"])
                        self.assertEqual(line["original_box"]["bounds"], source["original_bounds"])
                        self.assertEqual([w["text"] for w in line["words"]], source["text"].split())
                        for word, box in zip(line["words"], boxes[name, index], strict=True):
                            self.assertEqual(word["box"]["bounds"], box)
                            # Rotate each returned source rectangle forward to the independent ink bounds.
                            x, y, r, b = word["original_box"]["bounds"]
                            w, h = ref["width"], ref["height"]
                            self.assertTrue(0 <= x < r <= w and 0 <= y < b <= h)
                            for _ in range(ref["clockwise"]//90):
                                x, y, r, b = h-b, x, h-y, r
                                w, h = h, w
                            self.assertEqual([x,y,r,b], box)
                            counts[account] += 1
                self.assertEqual(len(lab.receipts()), 2*len(ref["lines"]))
        for account in api.ACCOUNTS:
            self.assertEqual((counts[account], totals[account]), (110,122398))

    async def test_depleted_gateway_window_is_authoritative(self):
        from . import line_inputs
        grants = dict(line_inputs.grants(), **{"original-v1":[api.PAGES["original-v1"]]})
        async with trial(rpm=5, allowance=api.Limits(5), fixtures=grants) as lab:
            for _ in range(2):
                self.assertEqual((await lab.read(api.NORTH))["status"], "success")
            result = await lab.read(api.NORTH, line_inputs.fixture(api.NORTH, "mixed-birds"))
            self.assertEqual(result["code"], "gateway_refused")
            self.assertFalse({"lines","copy_version","line_crops","usage","image_base64"} & result.keys())
            self.assertEqual(lab.statuses, [200]*5 + [429])
            self.assertEqual([r["line_index"] for r in result["gateway_calls"]], [0,1,2])
            self.assertEqual(len(lab.model_calls), 5)
            self.assertEqual(len(lab.rows(api.NORTH)), 10)
            fresh = await lab.read(api.SOUTH, line_inputs.fixture(api.SOUTH, "mixed-birds"))
            self.assertEqual(fresh["status"], "success")
            self.assertEqual(len(lab.receipts()), 10)
