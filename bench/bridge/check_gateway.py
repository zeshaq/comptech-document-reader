"""End-to-end proof for the isolated export loaded by bench.bridge.drill."""
import asyncio
import json
import unittest

from . import contract as api
from .gateway_lab import trial


class GatewayTests(unittest.IsolatedAsyncioTestCase):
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
