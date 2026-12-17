"""Read-only dashboard (loopback by default). Start gateway separately for live telemetry."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import threading
import time

from . import mqtt
from .__main__ import snapshot
from urllib.parse import urlsplit, parse_qs
from .diagnostics import diagnostic_state

WEB = Path(__file__).with_name("web") / "index.html"
DIAGNOSTICS_WEB = WEB.with_name("diagnostics.html")


def numeric(raw, key=None):
    if not isinstance(raw, str):
        return None
    pattern = (r"\b" + re.escape(key) + r"=" if key else r"=\s*") + r"([-+]?\d+(?:\.\d+)?)(?=;|\s|$)"
    match = re.search(pattern, raw)
    return float(match.group(1)) if match else None


def normalize_boiler(data):
    points = data.get("points", {})
    def raw(key):
        return points.get(key, {}).get("raw", "")
    def enum(key, field):
        match = re.search(r"\b" + field + r"=([^;]+)", raw(key))
        return match.group(1).strip() if match else None
    return {"flame": enum("flame", "onoff"), "status": enum("status", "boilerstatus"),
            "flow": numeric(raw("water"), "LWT_temp"), "return": numeric(raw("water"), "EWT_temp"),
            "pump": numeric(raw("pump")), "power": None, "dhw_current": None, "dhw_target": None}, {
            "request": [m.group(1) if (m:=re.search(r"\bz"+str(i)+r"_heat_request=(on|off)", raw("heat_request"))) else None for i in range(1,4)],
            "setpoint": None, "room_temperature": None}


def stamp(value):
    try:
        if isinstance(value, (int, float)) and not isinstance(value,bool) and math.isfinite(value):
            return float(value)/1000 if value > 1e11 else float(value)
        if isinstance(value, str):
            dt=datetime.fromisoformat(value.replace("Z","+00:00"))
            return dt.timestamp() if dt.tzinfo is not None else None
    except (ValueError, OverflowError):
        pass
    return None


def room_topics(config):
    return list(dict.fromkeys(r[key] for r in config.get("rooms", [])
                              for key in ("topic", "wall_topic") if r.get(key)))


def normalize_rooms(config, data, now):
    results=[]
    max_age=config.get("max_room_age_seconds",900)
    wall_max_age=config.get("max_wall_age_seconds",max_age)
    devices=data.get("devices",{})

    def report(topic, limit):
        entry=devices.get(topic,{})
        fields=entry.get("fields",{})
        sample=stamp(fields.get("last_seen"))
        age=now-sample if sample is not None and math.isfinite(sample) else None
        return fields, age, age is not None and 0<=age<=limit, entry.get("retained",False)

    def number(fields,key,low,high):
        value=fields.get(key)
        return value if isinstance(value,(int,float)) and not isinstance(value,bool) and low<=value<=high else None

    for room in config.get("rooms", []):
        fields,trv_age,trv_fresh,trv_retained=report(room["topic"],max_age)
        wall,wall_age,wall_fresh,wall_retained=report(room.get("wall_topic"),wall_max_age)
        ambient=number(wall,"temperature",-20,60)
        ambient_fresh=wall_fresh and ambient is not None
        target=number(fields,"occupied_heating_setpoint",0,50) if trv_fresh else None
        temperature=ambient if ambient_fresh else None
        results.append({"name":room["name"],"temperature":temperature,
                        "temperature_source":"wall" if room.get("wall_topic") else None,
                        "local":number(fields,"local_temperature",-20,60) if trv_fresh else None,
                        "target":target,"running":fields.get("running_state") if trv_fresh else None,
                        "battery":number(fields,"battery",0,100) if trv_fresh else None,
                        "humidity":number(wall,"humidity",0,100) if wall_fresh else None,
                        "wall_battery":number(wall,"battery",0,100) if wall_fresh else None,
                        "fresh":ambient_fresh,"wall_fresh":wall_fresh,"trv_fresh":trv_fresh,
                        "retained":wall_retained,"trv_retained":trv_retained,
                        "age_seconds":wall_age,"trv_age_seconds":trv_age,
                        "deficit":round(target-temperature,2) if target is not None and temperature is not None else None})
    return results


def demo_state():
    # Entirely synthetic fixture, not recordings from a private installation.
    rooms=[("Living Room",21.2,21.5,91,"heat"),("Bedroom",19.1,19.0,87,"idle"),
           ("Office",20.0,20.5,94,"heat"),("Bathroom",21.6,22.0,82,"heat"),
           ("Guest Room",18.5,18.0,95,"idle"),("Hallway",19.0,19.0,76,"idle")]
    return {"demo":True,"observed_at":time.time(),"ebus_connected":False,"mqtt_connected":False,
            "primary_room":"Living Room","boiler":{"flame":"on","status":"heating","flow":42.5,"return":32.0,
            "pump":25,"power":5.5,"dhw_current":41.2,"dhw_target":45.0},
            "energy":{"remocon_connected":False,"room_temperature":None,"setpoint":21.0,"request":["on","off","off"]},
            "rooms":[{"name":n,"temperature":t,"temperature_source":"wall","local":round(t+0.8,1),"target":sp,"battery":battery,
                      "running":run,"fresh":True,"wall_fresh":True,"trv_fresh":True,"retained":False,
                      "humidity":48,"wall_battery":96,"deficit":round(sp-t,2),"age_seconds":0,"trv_age_seconds":0} for n,t,sp,battery,run in rooms]}


class Monitor:
    def __init__(self, config, demo=False):
        self.config=config; self.demo=demo
        self.lock=threading.Lock()
        self.boiler={}; self.trv={}
    def poll_boiler(self):
        while True:
            try:
                data=snapshot()
            except Exception:
                data={}
            with self.lock:
                self.boiler=data
            time.sleep(self.config.get("boiler_interval_seconds",60))
    def poll_mqtt(self):
        topics=room_topics(self.config)
        if not topics:
            return
        while True:
            try:
                data=mqtt.collect(self.config.get("mqtt_host","127.0.0.1"),
                                  self.config.get("mqtt_port",1883),topics,20)
            except Exception:
                data={}
            with self.lock:
                # Sensors report asynchronously; keep each last complete device report
                # across windows. Its own timestamp determines freshness, never collection time.
                entries={**self.trv.get("devices",{}),**data.get("devices",{})}
                self.trv={**data,"devices":entries,"received_in_window":bool(data.get("devices"))}
            time.sleep(10)
    def start(self):
        if not self.demo:
            for task in (self.poll_boiler,self.poll_mqtt):
                threading.Thread(target=task,daemon=True).start()
    def state(self):
        if self.demo:
            return demo_state()
        with self.lock:
            data,trv=self.boiler,self.trv
        b,e=normalize_boiler(data)
        e["remocon_connected"]=self.config.get("remocon_connected")
        return {"demo":False,"boiler":b,"energy":e,"observed_at":data.get("observed_at"),
                "ebus_connected":any("raw" in item for item in data.get("points",{}).values()),
                "mqtt_connected":bool(trv.get("received_in_window")),"primary_room":self.config.get("primary_room"),
                "rooms":normalize_rooms(self.config,trv,time.time())}
    def diagnostics(self, hours=6, pressure_hours=24):
        return diagnostic_state(self.state(), hours, pressure_hours)


def handler_for(monitor):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url=urlsplit(self.path)
            if url.path=="/":
                content=WEB.read_bytes(); kind="text/html; charset=utf-8"
            elif url.path=="/api/state":
                content=json.dumps(monitor.state(),allow_nan=False).encode(); kind="application/json"
            elif url.path=="/diagnostics":
                content=DIAGNOSTICS_WEB.read_bytes(); kind="text/html; charset=utf-8"
            elif url.path=="/api/diagnostics":
                try:
                    query=parse_qs(url.query)
                    data=monitor.diagnostics(int(query.get("hours",["6"])[0]),int(query.get("pressure_hours",["24"])[0]))
                except ValueError:
                    self.send_error(400,"Unsupported period"); return
                content=json.dumps(data,allow_nan=False).encode(); kind="application/json"
            else:
                self.send_error(404); return
            self.send_response(200)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(content)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers(); self.wfile.write(content)
        def do_POST(self):
            self.send_error(405,"Read-only dashboard")
    return Handler


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo",action="store_true")
    source.add_argument("--config",type=Path)
    parser.add_argument("--port",type=int,default=5081)
    parser.add_argument("--demo-bind",default="127.0.0.1",help="Optional bind address for synthetic demo only")
    args=parser.parse_args()
    if not args.demo and args.demo_bind!="127.0.0.1":
        parser.error("--demo-bind is only permitted in demo mode")
    config=json.loads(args.config.read_text()) if args.config else {}
    for key in ("max_room_age_seconds","max_wall_age_seconds"):
        if key in config and (type(config[key]) not in (int,float) or not math.isfinite(config[key]) or config[key]<=0):
            parser.error(key+" must be a positive number")
    for room in config.get("rooms",[]):
        if room.get("wall_topic") and room["wall_topic"]==room["topic"]:
            parser.error("Wall sensor and TRV must use distinct topics")
    names=[r["name"] for r in config.get("rooms",[])]
    if len(names)!=len(set(names)):
        parser.error("Room display names must be unique")
    if config.get("boiler_interval_seconds",60)<30:
        parser.error("Boiler poll interval must be at least 30 seconds")
    monitor=Monitor(config,args.demo); monitor.start()
    server=ThreadingHTTPServer((args.demo_bind,args.port),handler_for(monitor))
    print(f"Dashboard: http://{args.demo_bind}:{args.port} ({'DEMO' if args.demo else 'READ ONLY'})",flush=True)
    server.serve_forever()

if __name__=="__main__":
    main()
