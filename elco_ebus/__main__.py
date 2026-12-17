"""Diagnostic command line: raw responses are retained without guessing units."""
import argparse
import json
import time
from . import client

POINTS = {
    "flame": ("boiler", "flame_active"),
    "status": ("boiler", "boiler_status"),
    "water": ("boiler", "flow_return_elco_test"),
    "return_temperature": ("boiler", "EWT_temp"),
    "pump": ("boiler", "pump_current_modulation"),
    "heat_request": ("energymgr", "heat_request_elco_test"),
}


def snapshot():
    result = {"observed_at": time.time(), "points": {}}
    for key, (circuit, name) in POINTS.items():
        try:
            raw = client.request("read", "-v", "-c", circuit, name)
            result["points"][key] = {"raw": raw, "received_at": time.time()}
        except (OSError, ValueError) as exc:
            result["points"][key] = {"error": str(exc)}
    return result


def main():
    parser = argparse.ArgumentParser(description="ELCO eBUS diagnostic client")
    parser.add_argument("action", choices=("info", "stats", "snapshot"))
    args = parser.parse_args()
    output = {"info": lambda: client.request("info"), "stats": client.stats, "snapshot": snapshot}[args.action]()
    print(output if isinstance(output, str) else json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
