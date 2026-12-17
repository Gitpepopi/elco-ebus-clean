import json
import unittest
from elco_ebus.server import normalize_boiler, normalize_rooms, demo_state, Monitor, WEB

class DashboardTests(unittest.TestCase):
    def test_boiler(self):
        b,e=normalize_boiler({"points":{"water":{"raw":"LWT_temp=39.6;EWT_temp=30.6;status_raw=1"},"flame":{"raw":"boiler flame_active onoff=on"},"heat_request":{"raw":"energymgr heat_request_elco_test z1_heat_request=on;z2_heat_request=off;z3_heat_request=off"}}})
        self.assertEqual((b["flow"],b["return"],b["flame"]),(39.6,30.6,"on"))
        self.assertEqual(e["request"],["on","off","off"])
        self.assertIsNone(b["power"])
    def test_rooms_require_timestamp(self):
        cfg={"rooms":[{"name":"Room A","topic":"trv","wall_topic":"wall"}]}
        data={"devices":{"trv":{"retained":True,"fields":{"local_temperature":23,"last_seen":950}},
                         "wall":{"retained":True,"fields":{"temperature":20}}}}
        r=normalize_rooms(cfg,data,1000)[0]
        self.assertFalse(r["fresh"])
        self.assertIsNone(r["temperature"])
        self.assertEqual(r["local"],23)
        data["devices"]["wall"]["fields"]["last_seen"]=950
        self.assertTrue(normalize_rooms(cfg,data,1000)[0]["fresh"])

    def test_separate_room_sensors(self):
        from elco_ebus.server import room_topics
        cfg={"rooms":[{"name":"Room A","topic":"trv","wall_topic":"wall"}]}
        data={"devices":{"trv":{"fields":{"local_temperature":24,"occupied_heating_setpoint":21,
                                            "running_state":"heat","last_seen":950}},
                         "wall":{"fields":{"temperature":19.5,"humidity":54,"last_seen":980}}}}
        r=normalize_rooms(cfg,data,1000)[0]
        self.assertEqual(room_topics(cfg),["trv","wall"])
        self.assertEqual((r["temperature"],r["local"],r["target"],r["humidity"],r["deficit"]),(19.5,24,21,54,1.5))
        self.assertEqual((r["age_seconds"],r["trv_age_seconds"]),(20,50))
        data["devices"]["trv"]["fields"]["last_seen"]=1
        r=normalize_rooms(cfg,data,1000)[0]
        self.assertEqual(r["temperature"],19.5)
        self.assertIsNone(r["target"])
        self.assertIsNone(r["deficit"])
        self.assertFalse(r["trv_fresh"])

    def test_no_trv_temperature_fallback(self):
        cfg={"rooms":[{"name":"Room A","topic":"trv","wall_topic":"wall"}],"max_wall_age_seconds":60}
        data={"devices":{"trv":{"fields":{"local_temperature":24,"last_seen":990}},
                         "wall":{"fields":{"temperature":20,"last_seen":900}}}}
        for sample in (900,1001,None,True):
            data["devices"]["wall"]["fields"]["last_seen"]=sample
            self.assertIsNone(normalize_rooms(cfg,data,1000)[0]["temperature"])
        data["devices"]["wall"]["fields"].update(last_seen=990,temperature=-1574.9)
        self.assertIsNone(normalize_rooms(cfg,data,1000)[0]["temperature"])
        del cfg["rooms"][0]["wall_topic"]
        self.assertIsNone(normalize_rooms(cfg,data,1000)[0]["temperature"])

    def test_demo_is_labelled(self):
        d=demo_state()
        self.assertTrue(d["demo"])
        self.assertFalse(d["mqtt_connected"])
        self.assertEqual(len(d["rooms"]),6)
    def test_empty_live_never_fabricates(self):
        d=Monitor({}).state()
        self.assertIsNone(d["boiler"]["flow"])
        self.assertFalse(d["ebus_connected"])
        self.assertEqual(d["rooms"],[])
    def test_no_private_mapping_or_control(self):
        html=WEB.read_text()
        for value in ["wallNames","/api/trv/setpoint","/api/logout","192.168."]:
            self.assertNotIn(value,html)
        self.assertIn("/api/state",html)
        self.assertIn("DEMO",html)

    def test_diagnostics_demo_periods(self):
        from elco_ebus.diagnostics import diagnostic_state
        d=diagnostic_state(demo_state(), 6, 24, now=360000)
        self.assertEqual(len(d["history"]["cycles"]),18)
        self.assertEqual(d["history"]["stats"]["short"],6)
        self.assertEqual(d["history"]["stats"]["ignitions"],18)
        self.assertEqual(len(d["pressure"]["points"]),97)
        self.assertEqual(d["pressure"]["points"][0]["ts"],360000-86400)
        self.assertEqual(len(diagnostic_state(demo_state(),1,1,now=360000)["history"]["cycles"]),3)
        with self.assertRaises(ValueError):
            diagnostic_state(demo_state(),3,24)

    def test_diagnostics_live_no_fixtures(self):
        d=Monitor({}).diagnostics()
        for key in ["control","errors","pressure","history"]:
            self.assertIsNone(d[key])
        self.assertFalse(d["state"]["demo"])

    def test_diagnostics_markup(self):
        from elco_ebus.server import DIAGNOSTICS_WEB
        html=DIAGNOSTICS_WEB.read_text()
        for value in ["Control Dynamic","pressureChart","Burner cycle history","/api/diagnostics","DEMO"]:
            self.assertIn(value,html)
        for value in ["SES360","/api/ses360","192.168.","/harmonogram","/sensory"]:
            self.assertNotIn(value,html)
