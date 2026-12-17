"""Diagnostic presentation data. Demo fixtures are never used in live mode."""
import math
import time

PERIODS = (1, 2, 6, 12, 24, 48, 168)
PRESSURE_PERIODS = (1, 6, 24, 48, 168)


def diagnostic_state(state, hours=6, pressure_hours=24, now=None):
    if hours not in PERIODS or pressure_hours not in PRESSURE_PERIODS:
        raise ValueError("Unsupported period")
    now = time.time() if now is None else now
    out = {"state": state, "hours": hours, "pressure_hours": pressure_hours,
           "control": None, "errors": None, "pressure": None, "history": None}
    if not state["demo"]:
        return out
    # Fixed repeating example, aligned to wall-clock hours. Not measured data.
    cycles = []
    end = int(now // 3600) * 3600
    for i in range(hours + 1):
        base = end - i * 3600
        for offset, duration, pause, ret, peak in (
            (120, 45, 720, 36.0, 49.0), (600, 1200, 435, 29.5, 45.0),
            (2400, 600, 600, 30.5, 44.0)):
            start = base + offset
            stop = start + duration
            if now - hours * 3600 < stop <= now:
                cycles.append({"start": start, "end": stop, "seconds": duration,
                               "pause": pause, "return_start": ret, "target": 43.0, "peak": peak})
    cycles.sort(key=lambda c: c["start"], reverse=True)
    lengths = [c["seconds"] for c in cycles]
    # Duty measures the intersection of sample runs with the selected period.
    runtime = 0
    for i in range(hours + 2):
        base = end - i * 3600
        for offset, duration in ((120, 45), (600, 1200), (2400, 600)):
            start = base + offset
            runtime += max(0, min(now, start + duration) - max(now-hours*3600, start))
    ignitions = sum(now-hours*3600 < end-i*3600+offset <= now
                    for i in range(hours+2) for offset in (120, 600, 2400))
    out["history"] = {"cycles": cycles, "observed_seconds": hours*3600, "gaps": 0,
                      "stats": {"ignitions": ignitions, "cycles": len(cycles),
                                "short": sum(n < 60 for n in lengths),
                                "average": sum(lengths)/len(lengths) if lengths else None,
                                "longest": max(lengths, default=None), "duty": runtime/(hours*3600)*100}}
    points = [{"ts": now - pressure_hours*3600*(96-i)/96,
               "value": round(1.25+0.07*math.sin(i/9)+0.025*math.cos(i/3), 2)} for i in range(97)]
    values = [p["value"] for p in points]
    out["pressure"] = {"current": values[-1], "min": min(values), "max": max(values),
                       "trend": round(values[-1]-values[0], 2), "points": points}
    out["control"] = {"target": 43.0, "dynamic_target": 43.0, "source": "Cooling (example)",
                      "flow_limit": 38.0, "return_limit": 30.0}
    out["errors"] = []  # Empty synthetic log, not a statement about a real boiler.
    return out
