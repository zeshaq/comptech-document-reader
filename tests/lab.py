"""Local scripted chat endpoint, deliberately confined to integration tests."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Event, Thread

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
        key = request["metadata"]["call_id"]
        server.headers[key] = dict(self.headers)
        server.calls.append((self.path, request))
        server.received.set()
        if server.wait_for_close:
            if not self.connection.recv(1):
                server.disconnected.set()
            return
        tokens = 21 if key == "second" else 20
        reply = dict(id="gw-" + key, model="scripted-ocr", model_version="fake-1",
                     usage=dict(prompt_tokens=tokens, completion_tokens=12,
                                total_tokens=tokens + 12),
                     choices=[dict(finish_reason="stop", message=dict(
                         role="assistant", content=json.dumps(server.page)))])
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
        server.disconnected = Event()
        return server
    raise RuntimeError("No local gateway port available")
