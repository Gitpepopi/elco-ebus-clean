"""Generate a private, standalone HTML diagnostic report from local JSON snapshots."""
import argparse
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

def esc(value):
    return html.escape(str(value), quote=True)

def fmt_time(value):
    try:
        return datetime.fromtimestamp(float(value), timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (ValueError, TypeError, OverflowError, OSError):
        return "Unknown"

def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def comparison(title, a, b, unit, decimals=0):
    scale = max(a, b, 1)
    return '<section class="comparison"><h3>'+esc(title)+'</h3>'+''.join(
        '<div class="barrow"><span>'+label+'</span><div class="track"><div class="bar '+css+
        '" style="width:'+str(round(value/scale*100,2))+'%"></div></div><b>'+
        f'{value:.{decimals}f} '+esc(unit)+'</b></div>'
        for label,css,value in (("Before","before",a),("After","after",b)))+'</section>'

def render(boiler=None, mqtt=None):
    points = (boiler or {}).get("points", {})
    devices = (mqtt or {}).get("devices", {})
    if not isinstance(points, dict) or not isinstance(devices, dict):
        raise ValueError("Invalid snapshot structure")
    cards = []
    for key in ("flame", "status", "water", "return_temperature", "pump", "heat_request"):
        val = points.get(key, {})
        label = "Received "+fmt_time(val.get("received_at")) if "raw" in val else "Unavailable"
        cards.append('<div class="card"><small>'+esc(key.replace("_"," ").title())+'</small><p>'+
                     esc(val.get("raw",val.get("error","No sample")))+'</p><small>'+esc(label)+'</small></div>')
    rows = []
    for topic, entry in sorted(devices.items()):
        fields = entry.get("fields", {})
        t, setpoint = fields.get("local_temperature"), fields.get("occupied_heating_setpoint")
        deficit = f"{setpoint-t:+.1f} K" if number(t) and number(setpoint) else "—"
        values = [topic, t if number(t) else "—", setpoint if number(setpoint) else "—", deficit,
                  fields.get("running_state","—"), fields.get("battery","—"),
                  "Retained • age uncertain" if entry.get("retained") else "Reported • age uncertain",
                  fields.get("last_seen","—")]
        rows.append("<tr>"+''.join("<td>"+esc(v)+"</td>" for v in values)+"</tr>")
    if not rows:
        rows.append('<tr><td colspan="8">No MQTT state received. No room demand inferred.</td></tr>')
    charts = comparison("Ignitions · 6 vs 8 December",240,48,"starts") + comparison("Short CH cycles · 6 vs 8 December",193,30,"cycles")+comparison("CH cycles per hour · v1.11",3.94,1.14,"/h",2)
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ELCO heating diagnostics</title><style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f7;color:#23313b;font:15px system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:28px}header{background:#183442;color:white;padding:28px;border-radius:14px}
h1{font-size:30px;margin:0 0 8px}h2{font-size:21px;margin:30px 0 12px}h3{font-size:16px;margin:0 0 14px}
small,.muted{color:#546774}header small{color:#c8dbe2}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.card,.comparison,.tablewrap{background:white;border:1px solid #dce5ea;border-radius:12px;padding:18px}.card p{font-size:17px;font-weight:600;overflow-wrap:anywhere}
.barrow{display:grid;grid-template-columns:60px 1fr 90px;gap:8px;align-items:center;margin:10px 0}.track{background:#eef1f3;border-radius:4px;height:20px;overflow:hidden}
.bar{height:20px;border-radius:4px}.before{background:#a5663a}.after{background:#287b77}b{font-variant-numeric:tabular-nums}.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #e3ebef;text-align:left}th{font-size:12px;text-transform:uppercase}
.note{border-left:4px solid #bc814a;padding:10px 15px;background:#fff7e9;line-height:1.55}.badge{display:inline-block;background:#d9ebe4;color:#205443;padding:5px 10px;border-radius:16px}
@media(max-width:600px){main{padding:12px}header{padding:20px}h1{font-size:24px}}
</style><main><header><small>ELCO eBUS / local diagnostic report</small><h1>Heating system diagnostics</h1><span class="badge">Read-only · snapshot</span></header>
<h2>Boiler telemetry</h2><p class="muted">Snapshot: """+esc(fmt_time((boiler or {}).get("observed_at")))+""" · Gateway receipt time is not sensor sample time.</p><div class="grid">"""+''.join(cards)+"""</div>
<h2>SONOFF TRVZB / room demand</h2><p class="muted">MQTT collection end: """+esc(fmt_time((mqtt or {}).get("collected_at")))+""" · """+esc(len(devices))+""" of """+esc((mqtt or {}).get("requested",0))+""" requested topics received.</p>
<div class="tablewrap"><table><thead><tr><th>Topic</th><th>Room °C</th><th>Setpoint °C</th><th>Deficit</th><th>State</th><th>Battery %</th><th>Data quality</th><th>Last seen (reported)</th></tr></thead><tbody>"""+''.join(rows)+"""</tbody></table></div>
<p class="muted">A positive temperature deficit suggests demand; it is not measured hydraulic flow or evidence of actual valve position.</p>
<h2>Historical anti-cycling research</h2><div class="grid">"""+charts+"""</div>
<p class="note">Observational comparisons, not controlled A/B trials. Outdoor temperatures differed (6/8 Dec: −0.3/1.9 °C median; v1.11: 9.66/3.79 °C mean). No gas savings proven. Historical control methods are not included in this read-only software.</p>
<footer class="muted">Unofficial research · no boiler or TRV commands are sent by this report.</footer></main></html>"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boiler", type=Path)
    parser.add_argument("--mqtt", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/dashboard.html"))
    args = parser.parse_args()
    load = lambda path: json.loads(path.read_text()) if path else None
    content = render(load(args.boiler), load(args.mqtt))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content)
    print(args.output)

if __name__ == "__main__":
    main()
