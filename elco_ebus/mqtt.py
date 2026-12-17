"""Passive collection from explicitly selected Zigbee2MQTT state topics."""
import argparse
import json
import math
import subprocess
import time

FIELDS = ("temperature", "humidity", "local_temperature", "occupied_heating_setpoint", "running_state",
          "system_mode", "battery", "last_seen")


def parse_line(line, allowed):
    try:
        retained, topic, payload = line.split("\t", 2)
        if topic not in allowed or retained not in ("0", "1"):
            return None
        payload = json.loads(payload)
        if not isinstance(payload, dict):
            return None
        fields = {}
        for key in FIELDS:
            value = payload.get(key)
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                if not isinstance(value, float) or math.isfinite(value):
                    fields[key] = value
        return topic, {"retained": retained == "1", "fields": fields}
    except (ValueError, TypeError):
        return None


def collect(host, port, topics, seconds):
    if not topics or any(not t or any(c in t for c in "#+\r\n\t") or t.endswith(("/set", "/get")) for t in topics):
        raise ValueError("Specify exact state topics, not wildcards or command topics")
    if not 1 <= seconds <= 120:
        raise ValueError("Collection duration must be 1–120 seconds")
    cmd = ["mosquitto_sub", "-h", host, "-p", str(port),
           "-W", str(seconds), "-F", r"%r\t%t\t%p"]
    for topic in topics:
        cmd.extend(["-t", topic])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=seconds + 5)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("MQTT collection exceeded its deadline") from exc
    entries = {}
    for line in proc.stdout.splitlines():
        result = parse_line(line, set(topics))
        if result:
            topic, data = result
            entries[topic] = data
    return {"collected_at": time.time(), "requested": len(set(topics)),
            "devices": entries, "subscriber_exit_code": proc.returncode,
            "note": "Collection end time, not sensor sample time. Missing and retained data may be stale."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--topic", action="append", required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.host, args.port, args.topic, args.seconds), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
