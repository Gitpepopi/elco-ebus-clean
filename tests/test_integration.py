import os
import pathlib
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from elco_ebus import client


class FakeEbusd(socketserver.StreamRequestHandler):
    def handle(self):
        command = self.rfile.readline().strip()
        self.wfile.write(b"version simulated\n\n" if command == b"info" else b"ERR: simulated\n\n")


class EndToEnd(unittest.TestCase):
    def test_gateway_with_simulator(self):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM):
                pass
        except PermissionError:
            self.skipTest("Execution environment forbids UNIX sockets")
        with tempfile.TemporaryDirectory() as temp, socketserver.TCPServer(("127.0.0.1", 0), FakeEbusd) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            gateway_socket = str(pathlib.Path(temp) / "gateway.sock")
            env = dict(os.environ, ELCO_EBUS_SOCKET=gateway_socket, ELCO_EBUSD_HOST="127.0.0.1",
                       ELCO_EBUSD_PORT=str(server.server_address[1]))
            process = subprocess.Popen([sys.executable, "-m", "elco_ebus.gateway"], env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                deadline = time.monotonic() + 5
                while not pathlib.Path(gateway_socket).exists():
                    if process.poll() is not None or time.monotonic() >= deadline:
                        self.fail("Gateway failed to start")
                    time.sleep(.025)
                with patch("elco_ebus.client.SOCKET", gateway_socket):
                    self.assertEqual(client.request("info"), "version simulated")
                    with self.assertRaises(OSError):
                        client.request("write", "-c", "boiler", "x", "1")
                    with self.assertRaises(OSError):
                        client.request("read", "-c", "boiler", "flame_active")
                    self.assertEqual(client.stats()["stats"]["completed"], 1)
            finally:
                process.terminate()
                process.communicate(timeout=5)
                server.shutdown()
                thread.join(timeout=5)
