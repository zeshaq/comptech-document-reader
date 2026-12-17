"""Loopback lab adapter. X-Test-Caller selects a fixture, never real authentication."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time

from .engine import failure, read

MAX_BODY = 1_500_000


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(self.server.timeout_seconds)
        super().setup()

    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.respond(code, failure("invalid_request")[1])

    def respond(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        started = time.monotonic()
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if (self.path != "/v1/read" or not 0 < length <= MAX_BODY
                    or self.headers.get_content_type() != "application/json"
                    or len(self.headers.get_all("Content-Length")) != 1
                    or "Transfer-Encoding" in self.headers
                    or len(self.headers.get_all("X-Test-Caller", [])) != 1):
                raise ValueError
            body = self.rfile.read(length)
            if len(body) != length:
                return
            status, obj = read(body, self.headers["X-Test-Caller"], self.server.gateway_port,
                               started + self.server.timeout_seconds, started)
        except ValueError:
            status, obj = failure("invalid_request")
        obj["elapsed_ms"] = int((time.monotonic() - started) * 1000)
        self.respond(status, obj)


class LabServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Do not emit tracebacks or client information on disconnect.
        pass


def make_server(gateway_port, *, port=0, timeout=2.0):
    if type(gateway_port) is not int or gateway_port not in range(4010, 4020):
        raise ValueError("Expected a local test gateway port in 4010–4019.")
    server = LabServer(("127.0.0.1", port), Handler)
    server.gateway_port = gateway_port
    server.timeout_seconds = min(timeout, 2.0)
    return server
