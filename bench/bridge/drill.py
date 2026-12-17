"""Run in a fresh process with a verified local export of the Gateway Python modules."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

REVISION = "de75435d9af8e22bb0300cb609b98ed98b3f6e65"
TREE = "f776f8254fa99049abd5e80e84a9f9ed50f8cd9d483c997459e636dd38724290"


def export(repo, directory):
    # Only committed Python files. Do not import the worktree or extract archive paths.
    data = subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), "archive",
                                    "--format=tar", REVISION, "gateway/comptech"],
                                   stderr=subprocess.DEVNULL,
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))
    package = directory / "gateway" / "comptech"
    package.mkdir(parents=True)
    (package.parent / "__init__.py").touch()
    with tarfile.open(fileobj=BytesIO(data)) as archive:
        for member in archive:
            path = Path(member.name)
            if member.isfile() and path.parent == Path("gateway/comptech") and path.suffix == ".py":
                (package / path.name).write_bytes(archive.extractfile(member).read())
    files = sorted(package.glob("*.py"))
    digest = sha256(b"".join(p.name.encode() + b"\0" + sha256(p.read_bytes()).digest() for p in files))
    if len(files) != 24 or digest.hexdigest() != TREE:
        raise ValueError("Gateway export differs from the approved local trial")


def main():
    if len(sys.argv) != 2 or sys.flags.optimize or "gateway" in sys.modules:
        raise SystemExit("Use python -B -m bench.bridge.drill /path/to/local/gateway/repository")
    denied = []

    def guard(event, args):
        if event in ("socket.bind", "socket.connect"):
            address = args[1]
            if isinstance(address, tuple) and address[0] == "127.0.0.1":
                return
        elif event == "socket.getaddrinfo":
            if args[0] in ("127.0.0.1", b"127.0.0.1"):
                return
        else:
            return
        denied.append(event)
        raise PermissionError("Trial must stay on IPv4 loopback")

    # Diffs and tracebacks can contain entire requests. Only emit aggregate outcomes.
    result = unittest.TestResult()
    try:
        with TemporaryDirectory() as directory, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            export(sys.argv[1], Path(directory))
            sys.path.insert(0, directory)
            sys.addaudithook(guard)
            from . import check_gateway
            suite = unittest.defaultTestLoader.loadTestsFromModule(check_gateway)
            suite.run(result)
    except Exception:
        raise SystemExit(f"Gateway {REVISION[:10]} · isolated trial could not run") from None
    if denied or not result.testsRun or not result.wasSuccessful() or result.skipped:
        raise SystemExit(f"Gateway {REVISION[:10]} · {result.testsRun} checks · "
                         f"{len(result.failures)} failures · {len(result.errors)} errors · "
                         f"{len(result.skipped)} skipped · {len(denied)} blocked connections")
    print(f"Gateway {REVISION[:10]} · {result.testsRun} checks passed · no off-loopback attempts")


if __name__ == "__main__":
    main()
