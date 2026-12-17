"""Run the two Reader routes and an exact, single-use scripted peer on loopback."""
import base64
from contextlib import contextmanager
from dataclasses import dataclass
import errno
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler
import json
import secrets
from threading import Lock, Thread

from reader import document_lab, engine, layout, png, server

USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def require(valid):
    if not valid:
        raise ValueError("Review trial and trace disagree")


@dataclass
class Exchange:
    status: int
    request: dict
    response: dict
    metadata: dict | None


class Peer(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(2)

    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            require(self.path == "/v1/chat/completions")
            length = int(self.headers["Content-Length"])
            require(0 < length < 3_000_000)
            request = engine.parse(self.rfile.read(length))
            version = request["metadata"]["copy_version"]
            with self.server.lock:
                job = self.server.job
                require(job is not None and job["metadata"] is None)
                expected = engine.payload(job["request"], version, reader_version=job["version"])
                require(engine.parse(expected) == request)
                job["metadata"] = request["metadata"]
            receipt = "rev-" + job["request"]["call_id"]
            if job["action"] == "stale":
                version = "old-copy"
            content = json.dumps(dict(page=1, copy_version=version, lines=job["lines"]))
            choice = dict(finish_reason="stop", message=dict(role="assistant", content=content))
            reply = dict(id=receipt, model=engine.MODEL, model_version=engine.MODEL_VERSION,
                         usage=USAGE, choices=[choice])
            status = 429 if job["action"] == "refused" else 200
            body = json.dumps(reply if status == 200 else {}).encode()
            self.send_response(status)
            self.send_header("X-Request-Id", receipt)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (KeyError, TypeError, ValueError):
            self.send_error(400)


def _peer():
    for port in server.LAB_PORTS:
        try:
            peer = server.LabServer(("127.0.0.1", port), Peer)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
        else:
            peer.lock = Lock()
            peer.job = None
            return peer
    raise OSError(errno.EADDRINUSE, "No local review peer port available")


@contextmanager
def _running(listener):
    with listener:
        thread = Thread(target=listener.serve_forever, kwargs=dict(poll_interval=.01), daemon=True)
        thread.start()
        try:
            yield listener
        finally:
            listener.shutdown()
            thread.join()


def _post(port, path, caller, request):
    conn = HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("POST", path, json.dumps(request),
                     {"Content-Type": "application/json", "X-Test-Caller": caller})
        with conn.getresponse() as http:
            require(http.getheader("Cache-Control") == "no-store")
            size = int(http.getheader("Content-Length"))
            require(0 < size <= 6_000_000)
            data = http.read(size+1)
            require(len(data) == size)
            return http.status, engine.parse(data)
    finally:
        conn.close()


@contextmanager
def laboratory():
    """No configurable host, external endpoint, credentials or reusable peer."""
    with _running(_peer()) as peer, _running(server.make_server(peer.server_port)) as lab:
        def read(doc, index, frame, lines, *, action="read", clockwise=0):
            require(action in ("read", "stale", "refused"))
            require(type(index) is int and 0 <= index < len(doc.pages))
            is_png = doc.media == "image/png"
            version = engine.VERSION if is_png else document_lab.VERSION
            path = "/v1/read" if is_png else document_lab.PATH
            digest = sha256(doc.data).hexdigest()
            request = dict(zip(engine.IDENTITY, engine.CALLERS[doc.caller]),
                           media_type=doc.media, sensitivity="synthetic", model_policy="offline",
                           document_version=digest, operation="printed", prepare=True,
                           clockwise=clockwise, check_digits=True, timeout_ms=2000,
                           page=index+1, max_pages=len(doc.pages), call_id=secrets.token_hex(16),
                           correlation_id=digest[:32], idempotency_key=secrets.token_hex(16))
            copy = layout.prepare(*png.decode(frame["raster"]), clockwise)
            job = dict(request=dict(request, image_base64=copy["image_base64"]),
                       lines=lines, version=version, action=action, metadata=None)
            body = dict(request, image_base64=base64.b64encode(doc.data).decode())
            with peer.lock:
                require(peer.job is None)
                peer.job = job
            try:
                status, response = _post(lab.server_port, path, doc.caller, body)
            finally:
                with peer.lock:
                    peer.job = None
            return Exchange(status, request, response, job["metadata"])

        yield read
