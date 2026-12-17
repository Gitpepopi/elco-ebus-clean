"""Limited, read-only TCP transport to ebusd, serialized by the gateway."""
import re
import socket
import time
from .config import HOST, PORT

NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\Z")
CIRCUITS = {"boiler", "energymgr"}
# No user-supplied flags, raw telegrams, write commands or message definitions.
OPTIONS = {"-v", "-V"}


def command_allowed(args):
    if not isinstance(args, (tuple, list)) or not args or not all(isinstance(a, str) for a in args):
        return False
    if tuple(args) == ("info",):
        return True
    verb, *rest = args
    if verb not in ("read", "find"):
        return False
    if rest and rest[0] in OPTIONS:
        rest = rest[1:]
    if len(rest) not in (2, 3) or rest[0] != "-c" or rest[1] not in CIRCUITS:
        return False
    if len(rest) == 2:
        return verb == "find"
    return NAME.fullmatch(rest[2]) is not None


def request(*args, timeout=15):
    if not command_allowed(args):
        raise ValueError("Command not allowed")
    deadline = time.monotonic() + timeout

    def remaining():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("eBUS TCP timeout")
        return seconds

    with socket.create_connection((HOST, PORT), timeout=remaining()) as sock:
        sock.settimeout(remaining())
        sock.sendall((" ".join(args) + "\n").encode())
        data = bytearray()
        while b"\n\n" not in data:
            sock.settimeout(remaining())
            part = sock.recv(16384)
            if not part:
                raise ConnectionError("Incomplete eBUS response")
            data.extend(part)
            if len(data) > 1_000_000:
                raise ValueError("eBUS response too large")
        response = bytes(data).split(b"\n\n", 1)[0].decode("utf-8").strip()
        if not response:
            raise ValueError("Empty eBUS response")
        return response
