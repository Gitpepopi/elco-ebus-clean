"""ELCO eBUS Gateway client."""

import json
import socket

from .config import SOCKET


def call(data, timeout=15):
    with socket.socket(
        socket.AF_UNIX,
        socket.SOCK_STREAM
    ) as sock:

        sock.settimeout(timeout + 2)
        sock.connect(SOCKET)

        sock.sendall(
            (json.dumps(data) + "\n").encode()
        )

        with sock.makefile("rb") as stream:
            raw = stream.readline(2000001)

        if (
            not raw
            or len(raw) > 2000000
            or not raw.endswith(b"\n")
        ):
            raise ConnectionError(
                "Invalid Gateway response"
            )

        result = json.loads(raw)

        if not isinstance(result, dict):
            raise ValueError("Invalid Gateway JSON")

        return result


def request(*args, timeout=15, source="telemetry"):
    result = call({
        "args": list(args),
        "timeout": timeout,
        "source": source
    }, timeout=timeout)

    response = result.get("response")

    if result.get("ok") and isinstance(response, str) and response:
        return response

    raise OSError(
        result.get("error") or response or "Gateway error"
    )


def stats():
    result = call({"action": "stats"})

    if not result.get("ok"):
        raise OSError("Gateway stats unavailable")

    return result
