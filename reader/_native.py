"""Bounded in-memory transport for the optional document decoders."""
import os
from pathlib import Path
import selectors
import signal
import struct
import subprocess
import sys

from . import layout, png
from .geometry import max_rise

MAX_BYTES = 16 * 1024 * 1024
MAX_PAGES = 32
MAX_SELECTED = 8
MAX_SOURCE_SIDE = 8192
MAX_SOURCE_PIXELS = 24_000_000

# Page count, number, raw size, orientation, lab size, encoded byte count.
FRAME = struct.Struct(">8I")
STATUS = {65: "invalid_document", 66: "page_limit", 67: "page_out_of_range",
          69: "decoder_unavailable", 70: "decoder_failure"}


class DocumentError(ValueError):
    """Public, content-free failure code. Never pass through a tool diagnostic."""

    def __init__(self, code="invalid_document"):
        self.code = code
        super().__init__(code)


def require(condition):
    if not condition:
        raise DocumentError()


def selection(count, first, last, ceiling):
    require(count > 0)
    if count > min(ceiling, MAX_PAGES):
        raise DocumentError("page_limit")
    if last is None:
        last = count
    if not 1 <= first <= last <= count:
        raise DocumentError("page_out_of_range")
    if last - first >= MAX_SELECTED:
        raise DocumentError("page_limit")
    return range(first, last + 1)


def check_source_size(width, height):
    require(0 < width <= MAX_SOURCE_SIDE and 0 < height <= MAX_SOURCE_SIDE
            and width * height <= MAX_SOURCE_PIXELS)


def fits_scan(width, height, clockwise):
    """Reserve the largest permitted column shift in the requested upright frame."""
    if clockwise is None:
        return True
    if clockwise in (90, 270):
        width, height = height, width
    padded = height + max_rise(width)
    return padded <= layout.MAX_SIDE and padded * width <= png.MAX_PIXELS


def _status(code):
    if not code:
        return
    if code == -signal.SIGXCPU:
        raise TimeoutError("Document rendering stopped")
    if code < 0:
        raise DocumentError("decoder_failure")
    raise DocumentError(STATUS.get(code, "invalid_document"))


def _transfer(child, data, limit, check):
    output = bytearray()
    pending = memoryview(data)
    with selectors.DefaultSelector() as events:
        events.register(child.stdin, selectors.EVENT_WRITE)
        events.register(child.stdout, selectors.EVENT_READ)
        events.register(child.stderr, selectors.EVENT_READ)
        while events.get_map():
            for key, _ in events.select(min(0.02, check())):
                pipe = key.fileobj
                if pipe is child.stdin:
                    try:
                        # A selectable pipe can accept at least PIPE_BUF bytes.
                        n = os.write(key.fd, pending[:4096])
                        pending = pending[n:]
                        if pending:
                            continue
                    except BrokenPipeError:
                        pass
                else:
                    part = os.read(key.fd, min(65536, limit + 1 - len(output)))
                    if part:
                        require(pipe is child.stdout and len(output) + len(part) <= limit)
                        output.extend(part)
                        continue
                events.unregister(pipe)
                pipe.close()
    while child.poll() is None:
        try:
            child.wait(timeout=min(0.02, check()))
        except subprocess.TimeoutExpired:
            continue
    check()
    _status(child.returncode)
    require(not pending)
    return output


def run(data, check, limit, mode, *args):
    """No intermediate files, user-controlled argv, inherited sockets or unbounded reads."""
    check()
    if sys.platform != "linux":
        raise DocumentError("decoder_unavailable")
    command = [sys.executable, "-I", "-B"]
    if sys.flags.no_site:
        command.append("-S")
    command.extend([str(Path(__file__).resolve().with_name("_worker.py")), mode, *map(str, args)])
    try:
        with subprocess.Popen(command, cwd="/", env={"LC_ALL": "C", "TZ": "UTC", "HOME": "/nonexistent"},
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              bufsize=0, close_fds=True) as child:
            try:
                return _transfer(child, data, limit, check)
            finally:
                # The worker cannot fork. It replaces itself when running Poppler.
                if child.poll() is None:
                    child.kill()
                child.wait()
    except TimeoutError:
        raise
    except (OSError, subprocess.SubprocessError):
        raise DocumentError("decoder_unavailable") from None
