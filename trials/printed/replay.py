"""Exercise the loopback reader with archived word evidence. Never contact a provider."""
import base64
import errno
import http.client
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import struct
from threading import Thread
import zlib

from PIL import Image

from reader.server import make_server

ROOT = Path(__file__).parent
FIXTURES = ROOT.parents[1] / "tests" / "fixtures"


def lab_image(name):
    def chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body
                + struct.pack(">I", zlib.crc32(tag + body)))

    with Image.open(ROOT / f"{name}.png") as page:
        width, height = page.size
        pixels = page.convert("L").tobytes()
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    rows = b"".join(b"\0" + pixels[i:i+width] for i in range(0, len(pixels), width))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
           + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return base64.b64encode(png).decode()


def archived(name):
    raw = json.loads((ROOT / f"{name}.result.json").read_text())
    data = json.loads(raw["answer"].removeprefix("```json").removesuffix("```"))
    # One word per synthetic line. No invented line-level predictions.
    lines = []
    for text, left, top, right, bottom, confidence in data["words"]:
        word = dict(text=text, script="Latin" if text.isascii() else "Bengali",
                    bounds=[left, top, right, bottom], confidence=confidence)
        lines.append(dict(word, words=[word]))
    return dict(page=1, copy_version="original-v1", lines=lines)


class Replay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        image = body["messages"][0]["content"][1]["image_url"]["url"]
        name = self.server.pages.get(image)
        if self.path != "/v1/chat/completions" or not name:
            self.send_error(400)
            return
        message = dict(role="assistant", content=json.dumps(archived(name)))
        answer = dict(id="replay-" + name, model="scripted-ocr", model_version="fake-1",
                      usage=dict(prompt_tokens=0, completion_tokens=0, total_tokens=0),
                      choices=[dict(finish_reason="stop", message=message)])
        data = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def bind(factory):
    for port in range(4010, 4020):
        try:
            return factory(port)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    raise RuntimeError("No free lab port")


def main():
    images = {name: lab_image(name) for name in ("english", "bangla", "mixed")}
    request = json.loads((FIXTURES / "request.json").read_text())
    with bind(lambda p: HTTPServer(("127.0.0.1", p), Replay)) as gateway, \
            bind(lambda p: make_server(gateway.server_port, port=p)) as reader:
        gateway.pages = {"data:image/png;base64," + v: k for k, v in images.items()}
        threads = [Thread(target=s.serve_forever) for s in (gateway, reader)]
        for thread in threads:
            thread.start()
        try:
            for name, image in images.items():
                request.update(image_base64=image, call_id=name, idempotency_key=name)
                client = http.client.HTTPConnection("127.0.0.1", reader.server_port, timeout=5)
                try:
                    client.request("POST", "/v1/read", json.dumps(request),
                                   {"Content-Type": "application/json", "X-Test-Caller": "lab-a"})
                    response = client.getresponse()
                    result = json.load(response)
                    if response.status != 200:
                        raise RuntimeError(result["error"]["code"])
                    words = [line["words"][0] for line in result["lines"]]
                    expected = archived(name)["lines"]
                    for word, source in zip(words, expected, strict=True):
                        if (word["text"], word["box"]["bounds"], word["confidence"]) != (
                                source["text"], source["bounds"], source["confidence"]):
                            raise ValueError("Evidence changed")
                    print(name, len(words), "words preserved:", " ".join(w["text"] for w in words))
                finally:
                    client.close()
        finally:
            reader.shutdown()
            gateway.shutdown()
            for thread in threads:
                thread.join()


if __name__ == "__main__":
    main()
