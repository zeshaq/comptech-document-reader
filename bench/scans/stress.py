"""Exercise raster and cancellation limits on synthetic patterns, without a model."""
from base64 import b64decode
from random import Random
from time import monotonic

from reader import png, scan
from reader.geometry import ScanLimit


def rasters():
    w, h = 2000, 1000
    yield "blank", w, h, bytes([150])*w*h
    yield "uneven", w, h, bytes(140+abs(x-1000)//10 for x in range(w))*h
    row = (bytes([28])*12 + bytes([221])*68) * 25
    gap = bytes([221])*w
    yield "625 regions", w, h, (gap*10 + row*17 + gap*13)*25
    row = (bytes([28])*20 + bytes([221])*20)*50
    yield "excess regions", w, h, (gap*10 + row*17 + gap*13)*25
    # Close to the 1 MiB upload cap with a compressible background.
    noise = Random(23)
    yield "partly noisy", w, h, b"".join(noise.randbytes(960)+gap[:1040] for _ in range(h))
    # This direct raster cannot be uploaded. Stress the preparation code alone.
    yield "dense noise", w, h, Random(42).randbytes(w*h)
    w, h = 4096, 488
    m = bytes([200])*w
    yield "wide", w, h, (m*4 + (bytes([20])*w)*3 + m*9)*30 + m*8
    yield "tall", h, w, (bytes([190])*h*112 + bytes([40])*h*16)*32


def run(name, w, h, raw):
    if len(raw) != w*h:
        raise ValueError("Invalid stress raster")
    try:
        source = png.encode(w, h, raw)
        size = len(b64decode(source))
    except ValueError:
        size = None
    begin = last = monotonic()
    longest = 0

    def checkpoint():
        nonlocal last, longest
        now = monotonic()
        longest = max(longest, now-last)
        last = now

    try:
        prepared = scan.prepare(w, h, raw, check=checkpoint)
        outcome = f"{len(prepared.bands)} lines, {len(prepared.regions)} regions"
        output = len(b64decode(prepared.image_base64, validate=True))
        if output > png.MAX_COPY_BYTES:
            raise ValueError("Exceeded reading copy limit")
    except ScanLimit as exc:
        outcome = f"refused ({exc})"
    checkpoint()
    elapsed = last-begin
    print(f"{name:16} {w:4}×{h:4} {str(size or 'raw only'):>8} bytes "
          f"{1000*elapsed:7.1f} ms  max gap {1000*longest:5.1f} ms  {outcome}")


if __name__ == "__main__":
    for case in rasters():
        run(*case)
