"""Loopback lab adapter. X-Test-Caller selects a fixture, never real authentication."""
import errno
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
import threading
import time

from . import document_lab
from .engine import failure, read

MAX_BODY = 1_500_000
LAB_PORTS = range(4010, 4020)
_DOCUMENT_UPLOADS = threading.BoundedSemaphore(2)


class Handler(BaseHTTPRequestHandler):
    def handle(self):
        self.started = time.monotonic()
        self.deadline = self.started + self.server.timeout_seconds

        # A socket timeout alone restarts with every byte of headers or body.
        def stop_upload():
            try:
                self.connection.shutdown(socket.SHUT_RD)
            except OSError:
                pass

        self.upload_timer = threading.Timer(self.server.timeout_seconds, stop_upload)
        self.upload_timer.start()
        try:
            super().handle()
        finally:
            self.upload_timer.cancel()
            self.upload_timer.join()

    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.respond(code, failure("invalid_request")[1])

    def respond(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        # After expiry, only attempt an immediate, non-blocking error response.
        self.connection.settimeout(max(0, self.deadline - time.monotonic()))
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.connection.settimeout(max(0, self.deadline - time.monotonic()))
        self.wfile.write(data)

    def disconnected(self):
        # The entire body has been read. In this one-request lab protocol,
        # caller EOF (including a half-close) cancels the exchange.
        try:
            return not self.connection.recv(1, socket.MSG_PEEK)
        except BlockingIOError:
            return False
        except OSError:
            return True

    def do_POST(self):
        document = self.path == document_lab.PATH
        admitted = False
        try:
            raw_length = self.headers.get("Content-Length", "").strip(" \t")
            if not raw_length.isascii() or not raw_length.isdecimal():
                raise ValueError
            length = int(raw_length)
            maximum = document_lab.MAX_BODY if document else MAX_BODY
            if (self.path not in ("/v1/read", document_lab.PATH) or not 0 < length <= maximum
                    or self.headers.get_content_type() != "application/json"
                    or len(self.headers.get_all("Content-Length")) != 1
                    or "Transfer-Encoding" in self.headers
                    or len(self.headers.get_all("X-Test-Caller", [])) != 1):
                raise ValueError
            if document:
                if len(self.headers.get_all("Content-Type", [])) != 1 or "Content-Encoding" in self.headers:
                    raise ValueError
                admitted = _DOCUMENT_UPLOADS.acquire(blocking=False)
            if document and not admitted:
                status, obj = failure("reader_busy", reader_version=document_lab.VERSION)
            else:
                body = self.rfile.read(length)
                self.upload_timer.cancel()
                if time.monotonic() >= self.deadline:
                    status, obj = failure("timeout")
                elif len(body) != length:
                    return
                else:
                    self.connection.setblocking(False)
                    status, obj = read(body, self.headers["X-Test-Caller"], self.server.gateway_port,
                                       self.deadline, self.started, self.disconnected, document=document)
                del body
        except ValueError:
            status, obj = failure("timeout" if time.monotonic() >= self.deadline else "invalid_request")
        finally:
            if admitted:
                _DOCUMENT_UPLOADS.release()
        obj["elapsed_ms"] = int((time.monotonic() - self.started) * 1000)
        self.respond(status, obj)


class LabServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Do not emit tracebacks or client information on disconnect.
        pass


def make_server(gateway_port, *, port=0, timeout=2.0):
    if type(gateway_port) is not int or gateway_port not in LAB_PORTS:
        raise ValueError("Expected a local test gateway port in 4010–4019.")
    if type(port) is not int or (port and port not in LAB_PORTS):
        raise ValueError("Expected a local reader port in 4010–4019.")
    for candidate in (port,) if port else LAB_PORTS:
        if candidate == gateway_port:
            continue
        try:
            server = LabServer(("127.0.0.1", candidate), Handler)
        except OSError as exc:
            if port or exc.errno != errno.EADDRINUSE:
                raise
            continue
        server.gateway_port = gateway_port
        server.timeout_seconds = min(timeout, 2.0)
        return server
    raise OSError(errno.EADDRINUSE, "No local reader port available")
