import unittest
from unittest.mock import patch
from elco_ebus.dashboard import render
from elco_ebus.mqtt import collect, parse_line

class MqttTests(unittest.TestCase):
    def test_exact_topic_and_retention(self):
        topic = "zigbee2mqtt/Test Room"
        parsed = parse_line('1\t'+topic+'\t{"local_temperature":19.2,"occupied_heating_setpoint":20,"extra":"private"}',{topic})
        self.assertEqual(parsed[0],topic)
        self.assertTrue(parsed[1]["retained"])
        self.assertNotIn("extra", parsed[1]["fields"])
    def test_wall_sensor_fields(self):
        parsed=parse_line('0\twall\t{"temperature":20.3,"humidity":48,"last_seen":1000,"private":"x"}',{"wall"})
        self.assertEqual(parsed[1]["fields"],{"temperature":20.3,"humidity":48,"last_seen":1000})

    def test_unselected_and_malformed(self):
        self.assertIsNone(parse_line('0\tx\t{}',{"y"}))
        self.assertIsNone(parse_line('bad',{"x"}))
    def test_no_command_topic(self):
        with patch("elco_ebus.mqtt.subprocess.run") as run:
            for topic in ["zigbee2mqtt/+", "zigbee2mqtt/test/set", "zigbee2mqtt/test/get"]:
                with self.assertRaises(ValueError):
                    collect("localhost",1883,[topic],5)
            run.assert_not_called()
    def test_missing_data_not_inferred(self):
        self.assertIn("No room demand inferred",render())
        self.assertIn("Unavailable",render())
    def test_html_escaping(self):
        report=render({"points":{"flame":{"raw":"<script>bad</script>"}}}, {"devices":{"<test>":{"fields":{"local_temperature":19,"occupied_heating_setpoint":20}}}})
        self.assertNotIn("<script>",report)
        self.assertIn("&lt;test&gt;",report)
        self.assertIn("+1.0 K",report)
    def test_known_comparisons(self):
        report=render()
        for value in ["240 starts", "48 starts", "3.94 /h", "1.14 /h"]:
            self.assertIn(value,report)
