"""Exercise lab exchanges entirely in memory, with no live gateway or OCR."""
import json
import time

from reader import engine, layout
from reader.gateway import Gateway


class LineScript(Gateway):
    """Match each exact crop to its scripted response, with no socket."""

    def __init__(self, width, pixels, bands, lines, version):
        super().__init__(None, time.monotonic()+2, lambda: False, engine.MAX_REPLY)
        self.version = version
        self.crops = []
        for (top, bottom), line in zip(bands, lines, strict=True):
            if not top <= line["bounds"][1] < line["bounds"][3] <= bottom:
                raise ValueError("Scripted line falls outside the crop")
            relative = json.loads(json.dumps(line))
            for item in (relative, *relative["words"]):
                item["bounds"][1] -= top
                item["bounds"][3] -= top
            self.crops.append((layout.line_png(width, pixels, top, bottom), relative))

    def post(self, body, receipt):
        request = json.loads(body)
        index = receipt["line_index"]
        version = request["metadata"]["copy_version"]
        expected, line = self.crops[index]
        image = request["messages"][0]["content"][1]["image_url"]["url"]
        if (image != "data:image/png;base64," + expected
                or request["metadata"]["line_index"] != index
                or request["metadata"]["reader_version"] != self.version):
            raise ValueError("Unexpected scripted crop")
        page = dict(page=1, copy_version=version, lines=[line])
        message = dict(role="assistant", content=json.dumps(page))
        response = dict(id=f"demo-{index}", model=engine.MODEL, model_version=engine.MODEL_VERSION,
                        usage=dict(prompt_tokens=0, completion_tokens=0, total_tokens=0),
                        choices=[dict(finish_reason="stop", message=message)])
        result = json.dumps(response).encode()
        self.remaining_bytes -= len(result)
        if self.remaining_bytes < 0:
            raise ValueError("Scripted reply budget exceeded")
        return result


def read(key, copy, pixels, bands, lines, *, geometry=None):
    request = dict(zip(engine.IDENTITY, engine.CALLERS["lab-a"]), call_id=key,
                   correlation_id=key+"-demo", **engine.FIXED)
    version = engine.LINE_VERSION if geometry is None else engine.SCAN_VERSION
    script = LineScript(copy["width"], pixels, bands, lines, version)
    trace = {}
    result = engine.read_lines(request, copy, pixels, bands, script, trace, geometry=geometry)
    if len(trace["gateway_calls"]) != len(lines):
        raise ValueError("Missing scripted receipt")
    return result
