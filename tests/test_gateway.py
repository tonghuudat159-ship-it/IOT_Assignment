import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

from gateway.config import load_settings
from gateway.events import EventStore
from gateway.http_api import GatewayServer
from gateway.state import CommandError, GatewayState

TOKEN = "test-only-token-with-length"
BOARD = "desk-board"
PHONE = "desk-phone"


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "events.sqlite3"
        self.events = EventStore(self.db)
        self.state = GatewayState(BOARD, PHONE, 1, 2, cloud_enabled=True)
        settings = SimpleNamespace(device_token=TOKEN)
        self.server = GatewayServer(settings, self.state, self.events, ("127.0.0.1", 0))
        self.thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, *, board=False, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        fields = dict(headers or {})
        if board:
            fields["Authorization"] = f"Bearer {TOKEN}"
        if body is not None:
            fields["Content-Type"] = "application/json"
            body = json.dumps(body)
        try:
            conn.request(method, path, body=body, headers=fields)
            response = conn.getresponse()
            raw = response.read()
            if raw and response.getheader("Content-Type", "").startswith("application/json"):
                raw = json.loads(raw)
            return response.status, raw
        finally:
            conn.close()

    def test_config_keeps_software_usable_locally_without_cloud(self):
        template = Path("gateway/config.example.toml").read_text(encoding="utf-8")
        path = Path(self.temp.name) / "settings.toml"
        path.write_text(template.replace('token = ""', f'token = "{TOKEN}"', 1), encoding="utf-8")
        settings = load_settings(path)
        self.assertEqual(settings.board_id, BOARD)
        self.assertIsNone(settings.coreiot)
        self.assertEqual(settings.event_database.parent, path.parent)

    def test_device_auth_validation_and_dashboard_assets(self):
        path = f"/api/v1/devices/{BOARD}/telemetry"
        status, _ = self.request("POST", path, {"light_raw": 600, "led_on": False})
        self.assertEqual(status, 401)
        status, _ = self.request("POST", path, {"light_raw": True, "led_on": False}, board=True)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", path, {"light_raw": 600, "led_on": False}, board=True)
        self.assertEqual(status, 202)
        status, state = self.request("GET", "/api/local/state")
        self.assertEqual(status, 200)
        self.assertTrue(state["devices"][BOARD]["online"])
        self.assertEqual(state["devices"][BOARD]["sample"]["values"]["light_raw"], 600)
        self.assertEqual(self.request("GET", "/", headers={"Host": "desk.invalid"})[0], 403)
        self.assertEqual(self.request("GET", "/", headers={"Origin": "http://desk.invalid"})[0], 403)
        self.assertEqual(self.request("GET", "/")[0], 200)
        self.assertEqual(self.request("GET", "/ui.js")[0], 200)

    def test_local_control_requires_matching_acknowledgement(self):
        nodes = f"/api/v1/devices/{BOARD}/commands"
        self.assertEqual(self.request("GET", f"{nodes}/next", board=True)[0], 204)
        status, submitted = self.request("POST", "/api/local/commands",
                                         {"method": "setLed", "params": {"enabled": True}})
        self.assertEqual(status, 202)
        self.assertEqual(submitted["status"], "pending")
        _, command = self.request("GET", f"{nodes}/next", board=True)
        self.assertEqual(command["id"], submitted["id"])
        self.assertEqual(self.request("GET", f"{nodes}/next", board=True)[1], command)
        ack_path = f"{nodes}/{command['id']}/ack"
        self.assertEqual(self.request("POST", ack_path, {"ok": True, "led_on": False}, board=True)[0], 409)
        status, confirmed = self.request("POST", ack_path, {"ok": True, "led_on": True}, board=True)
        self.assertEqual(status, 200)
        self.assertEqual(confirmed["status"], "succeeded")
        self.assertEqual(self.request("POST", ack_path, {"ok": True, "led_on": True}, board=True)[1],
                         confirmed)
        self.assertEqual(self.request("GET", f"{nodes}/next", board=True)[0], 204)

    def test_expired_command_cannot_be_acknowledged(self):
        times = iter([2.0, 3.0, 3.0])
        state = GatewayState(BOARD, PHONE, 1, 2, False, clock=lambda: next(times))
        command = state.submit(True)
        self.assertEqual(state.command(command["id"])["status"], "expired")
        with self.assertRaisesRegex(CommandError, "device_timeout"):
            state.acknowledge(command["id"], {"ok": True, "led_on": True})


if __name__ == "__main__":
    unittest.main()
