"""ELCO eBUS gateway — derived from the December 17 research snapshot."""

import json
import time
import queue
import socketserver
import threading
import itertools

from concurrent.futures import Future
from .transport import request, command_allowed
from .config import SOCKET, prepare_socket_dir


QUEUE = queue.PriorityQueue(maxsize=64)
SEQ = itertools.count()
LOCK = threading.Lock()

STATS = {
    "submitted": 0,
    "transport_calls": 0,
    "cache_hits": 0,
    "completed": 0,
    "errors": 0,
    "expired": 0,
    "busy": 0,
    "active": 0
}


def inc(key, value=1):
    with LOCK:
        STATS[key] += value


def priority(args, source="telemetry"):

    # Priority is scheduling metadata,
    # not permission to write to the boiler.

    if source == "auto":
        if "heat_request_elco_test" in args:
            return 1
        return 2

    critical = {
        "flame_active",
        "boiler_status",
        "flow_return_elco_test",
        "EWT_temp",
        "heat_request_elco_test",
        "pump_current_modulation"
    }

    if any(x in critical for x in args):
        return 3

    return 4


# Cache only identical display snapshots.
# Never cache forced reads, HEX or control data.

CACHE_TTL = 1.0

CACHEABLE = {
    ("find", "-c", "boiler"),
    ("find", "-c", "energymgr")
}

CACHE = {}
COMMAND_STATS = {}


def metric(args, **changes):
    key = " ".join(args)

    with LOCK:
        if key not in COMMAND_STATS:
            if len(COMMAND_STATS) >= 128:
                key = "OTHER"

        item = COMMAND_STATS.setdefault(key, {
            "requests": 0,
            "transport_calls": 0,
            "cache_hits": 0,
            "ok": 0,
            "errors": 0,
            "last_error": None
        })

        for name, value in changes.items():
            if name == "last_error":
                item[name] = value
            else:
                item[name] += value


def gateway_read(args, timeout):
    key = tuple(args)

    metric(args, requests=1)

    if key in CACHEABLE:
        cached = CACHE.get(key)

        if cached is not None:
            value, ts = cached
            age = time.monotonic() - ts

            if age <= CACHE_TTL:
                inc("cache_hits")
                metric(args, cache_hits=1, ok=1)

                return value, True, round(age * 1000, 1)

    inc("transport_calls")
    metric(args, transport_calls=1)

    try:
        result = request(*args, timeout=timeout)

    except Exception as exc:
        metric(
            args,
            errors=1,
            last_error=str(exc)[:300]
        )
        raise

    if result.upper().startswith("ERR:"):
        metric(
            args,
            errors=1,
            last_error=result[:300]
        )
    else:
        metric(args, ok=1)

        if key in CACHEABLE:
            CACHE[key] = (
                result,
                time.monotonic()
            )

    return result, False, 0.0


def clear_stale_socket(path):
    import os
    import stat
    import socket
    from pathlib import Path

    p = Path(path)

    try:
        st = p.lstat()
    except FileNotFoundError:
        return

    if not stat.S_ISSOCK(st.st_mode):
        raise RuntimeError("Socket path is not a socket")

    if st.st_uid != os.getuid():
        raise RuntimeError("Unexpected socket owner")

    with socket.socket(
        socket.AF_UNIX,
        socket.SOCK_STREAM
    ) as probe:
        probe.settimeout(1)

        try:
            probe.connect(str(p))
        except ConnectionRefusedError:
            p.unlink()
            return
        except FileNotFoundError:
            return

    raise RuntimeError("Gateway socket already active")


def worker():
    while True:
        prio, seq, deadline, args, future = QUEUE.get()

        active = False

        try:
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                inc("expired")
                raise TimeoutError("Queue timeout")

            inc("active")
            active = True

            started = time.monotonic()

            result, cache_hit, snapshot_age = gateway_read(
                args,
                timeout=remaining
            )

            if result.upper().startswith("ERR:"):
                inc("errors")
            else:
                inc("completed")

            future.set_result({
                "ok": not result.upper().startswith("ERR:"),
                "response": result,
                "cache_hit": cache_hit,
                "gateway_snapshot_age_ms": snapshot_age,
                "duration_ms": round(
                    (time.monotonic() - started) * 1000, 1
                )
            })

        except Exception as exc:
            if active:
                inc("errors")

            future.set_result({
                "ok": False,
                "error": str(exc)
            })

        finally:
            if active:
                inc("active", -1)

            QUEUE.task_done()


class Handler(socketserver.StreamRequestHandler):

    def handle(self):
        self.request.settimeout(3)

        try:
            raw = self.rfile.readline(16385)

            if len(raw) > 16384:
                raise ValueError("Request too large")

            data = json.loads(raw)

            if data.get("action") == "stats":

                with LOCK:
                    stats = dict(STATS)
                    commands = {
                        k: dict(v)
                        for k, v in COMMAND_STATS.items()
                    }

                reply = {
                    "ok": True,
                    "stats": stats,
                    "commands": commands,
                    "queued": QUEUE.qsize()
                }

            else:
                args = data["args"]

                if (
                    not isinstance(args, list)
                    or not args
                    or not all(
                        isinstance(x, str)
                        and x
                        and "\n" not in x
                        and "\r" not in x
                        for x in args
                    )
                ):
                    raise ValueError("Invalid command")

                # Stage 1: telemetry only.
                # No hex, write or boiler control.
                if not command_allowed(args):
                    raise ValueError("Command not allowed")

                source = data.get(
                    "source", "telemetry"
                )

                if source not in ("auto", "telemetry"):
                    raise ValueError("Invalid source")

                timeout = float(
                    data.get("timeout", 15)
                )

                if not 1 <= timeout <= 30:
                    raise ValueError("Invalid timeout")

                deadline = time.monotonic() + timeout
                future = Future()

                try:
                    QUEUE.put_nowait((
                        priority(args, source),
                        next(SEQ),
                        deadline,
                        args,
                        future
                    ))

                except queue.Full:
                    inc("busy")
                    raise RuntimeError("Gateway queue full")

                inc("submitted")

                reply = future.result(
                    timeout=timeout + 1
                )

        except Exception as exc:
            reply = {
                "ok": False,
                "error": str(exc)
            }

        try:
            self.wfile.write(
                (json.dumps(reply) + "\n").encode()
            )

        except OSError:
            pass


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


def main():

    import os

    os.umask(0o077)

    prepare_socket_dir()
    clear_stale_socket(SOCKET)

    with Server(SOCKET, Handler) as server:

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

        print(
            "ELCO EBUS GATEWAY | READY",
            flush=True
        )

        print(
            "ONE WORKER | TELEMETRY ONLY",
            flush=True
        )

        print(
            "BOILER WRITES DISABLED",
            flush=True
        )

        server.serve_forever()


if __name__ == "__main__":
    main()
