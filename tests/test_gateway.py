import unittest
from unittest.mock import patch
from elco_ebus import gateway, client, transport


class Commands(unittest.TestCase):
    def test_allowed(self):
        for args in [("info",), ("find", "-c", "boiler"),
                     ("read", "-v", "-c", "energymgr", "heat_request_elco_test")]:
            self.assertTrue(transport.command_allowed(args), args)

    def test_denied(self):
        for args in [("write", "-c", "boiler", "foo", "1"),
                     ("hex", "deadbeef"), ("read", "-h", "deadbeef"),
                     ("read", "-c", "boiler", "foo\nwrite x"),
                     ("info", "extra"), ("read", "-c", "boiler", "-def"),
                     ("find", "-d", "-c", "boiler")]:
            self.assertFalse(transport.command_allowed(args), args)

    def test_transport_rejects_before_connection(self):
        with patch("elco_ebus.transport.socket.create_connection") as connect:
            with self.assertRaises(ValueError):
                transport.request("hex", "deadbeef")
            connect.assert_not_called()


class Cache(unittest.TestCase):
    def setUp(self):
        gateway.CACHE.clear()

    def test_display_cache(self):
        with patch("elco_ebus.gateway.request", return_value="sample") as request:
            self.assertFalse(gateway.gateway_read(["find", "-c", "boiler"], 2)[1])
            self.assertTrue(gateway.gateway_read(["find", "-c", "boiler"], 2)[1])
            request.assert_called_once()

    def test_no_read_cache(self):
        with patch("elco_ebus.gateway.request", return_value="sample") as request:
            for _ in range(2):
                self.assertFalse(gateway.gateway_read(["read", "-c", "boiler", "flame_active"], 2)[1])
            self.assertEqual(request.call_count, 2)

    def test_error_not_cached(self):
        with patch("elco_ebus.gateway.request", return_value="ERR: read timeout") as request:
            for _ in range(2):
                self.assertFalse(gateway.gateway_read(["find", "-c", "boiler"], 2)[1])
            self.assertEqual(request.call_count, 2)

    def test_client_propagates_error(self):
        with patch("elco_ebus.client.call", return_value={"ok": False, "response": "ERR: read timeout"}):
            with self.assertRaises(OSError):
                client.request("info")
