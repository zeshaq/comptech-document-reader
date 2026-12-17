"""Local scripted chat endpoint, deliberately confined to integration tests."""
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import json
from pathlib import Path
import socket
from threading import Event, Thread
import unittest
from unittest.mock import patch

from reader.server import make_server

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))


@contextmanager
def running(server):
    ready = Event()
    stopped = Event()
    server.service_actions = ready.set

    def serve():
        try:
            server.serve_forever(poll_interval=0.01)
        finally:
            stopped.set()

    thread = Thread(target=serve, daemon=True)
    thread.start()
    try:
        if not ready.wait(2):
            raise TimeoutError("Server startup")
        yield server
    finally:
        Thread(target=server.shutdown, daemon=True).start()
        if not stopped.wait(3):
            raise TimeoutError("Server shutdown")
        server.server_close()
        thread.join(1)


class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        server = self.server
        self.connection.settimeout(2)
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        metadata = request["metadata"]
        key = metadata["call_id"]
        if "line_index" in metadata:
            key = metadata["copy_version"]
        server.headers[key] = dict(self.headers)
        server.calls.append((self.path, request))
        server.received.set()
        if server.wait_for_close:
            server.waiting_for_close.set()
            if not self.connection.recv(1):
                server.disconnected.set()
            return
        tokens = 21 if metadata["call_id"] == "second" else 20
        page = server.page(request) if callable(server.page) else server.page
        receipt = key if len(key) <= 77 else sha256(key.encode("ascii")).hexdigest()
        reply = dict(id="gw-" + receipt, model="scripted-ocr", model_version="fake-1",
                     usage=dict(prompt_tokens=tokens, completion_tokens=12,
                                total_tokens=tokens + 12),
                     choices=[dict(finish_reason="stop", message=dict(
                         role="assistant", content=json.dumps(page)))])
        status, body = server.script(reply)
        if status == 0:
            return
        try:
            self.send_response(status)
            self.send_header("X-Request-Id", reply["id"])
            if status == 307:
                self.send_header("Location", "http://127.0.0.1:1/untrusted")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass


def success(reply):
    return 200, json.dumps(reply).encode()


def gateway():
    for port in range(4010, 4020):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), GatewayHandler)
        except OSError:
            continue
        server.script = success
        server.page = fixture("gateway")
        server.calls = []
        server.headers = {}
        server.received = Event()
        server.wait_for_close = False
        server.waiting_for_close = Event()
        server.disconnected = Event()
        return server
    raise RuntimeError("No local gateway port available")


class ReadCase(unittest.TestCase):
    def setUp(self):
        self.fake = self.enterContext(running(gateway()))
        self.server = self.enterContext(running(make_server(self.fake.server_port)))
        self.req = fixture("request")
        self.destinations = []
        self.denied = []
        connect = socket.socket.connect
        allowed = {self.server.server_address, self.fake.server_address}

        def guarded(sock, address):
            if address not in allowed:
                self.denied.append(address)
                raise OSError("Unexpected connection")
            self.destinations.append(address)
            return connect(sock, address)

        self.enterContext(patch.object(socket.socket, "connect", guarded))
        self.enterContext(patch.object(socket.socket, "connect_ex", guarded))
        self.enterContext(patch.dict("os.environ", {
            "HTTP_PROXY": "http://127.0.0.1:1", "NO_PROXY": "",
            "http_proxy": "http://127.0.0.1:1", "no_proxy": "",
        }))

    def tearDown(self):
        self.assertEqual(self.denied, [])

    def post(self, req=None, caller="lab-a", disconnect=False):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        try:
            data = json.dumps(self.req if req is None else req)
            conn.request("POST", "/v1/read", data,
                         {"Content-Type": "application/json", "X-Test-Caller": caller})
            if disconnect:
                self.assertTrue(self.fake.received.wait(1))
                return
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def check_error(self, status, code, message, **kwargs):
        actual, reply = self.post(**kwargs)
        self.assertEqual(actual, status)
        self.assertEqual(reply["status"], "failure")
        self.assertEqual(reply["error"], {"code": code, "message": message})
        self.assertNotIn("lines", reply)
        return reply

    def invalid_reply(self):
        return self.check_error(502, "invalid_reply", "The test gateway returned invalid evidence.")
