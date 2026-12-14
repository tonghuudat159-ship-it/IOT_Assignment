import json
import tempfile
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace

from gateway.config import CoreIotSettings, PhoneSettings, load_settings
from gateway.coreiot import CONNECT_TOPIC, DISCONNECT_TOPIC, TELEMETRY_TOPIC, CoreIotBridge
from gateway.events import EventStore
from gateway.http_api import GatewayServer
from gateway.motion import CALIBRATION_WINDOWS, WINDOW_SAMPLES, MotionDetector
from gateway.phyphox import PhyphoxWorker, parse_sample
from gateway.state import CommandError, GatewayState

TOKEN = "test-only-token-with-length"
BOARD = "desk-board"
PHONE = "desk-phone"
DEVICES = {BOARD: "Board test profile", PHONE: "Phone test profile"}


class AcknowledgingMqtt:
    """Test double for MQTT transport. Recorded publishes are synthetic."""

    def __init__(self):
        self.records = []
        self.connected = Event()

    def connect_async(self, host, port, keepalive):
        self.connected.set()

    def loop_start(self):
        self.on_connect(self, None, None, SimpleNamespace(is_failure=False), None)

    def subscribe(self, topic, qos):
        self.on_subscribe(self, None, 1, [SimpleNamespace(is_failure=False)], None)
        return 0, 1

    def publish(self, topic, payload, qos):
        self.records.append((topic, json.loads(payload), qos))
        return SimpleNamespace(rc=0, wait_for_publish=lambda timeout: None,
                               is_published=lambda: True)

    def inject_rpc(self, device, rpc_id, method="setLed", params=None):
        payload = json.dumps({"device": device, "data": {
            "id": rpc_id, "method": method, "params": params,
        }}).encode()
        self.on_message(self, None, SimpleNamespace(topic="v1/gateway/rpc", payload=payload))

    def disconnect(self):
        self.on_disconnect(self, None, None, None, None)

    def loop_stop(self):
        self.connected.clear()


def wait_for(operation, timeout=2):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        result = operation()
        if result is not None and result is not False:
            return result
        sleep(0.01)
    raise AssertionError("Expected operation within test deadline")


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

    def connect_bridge(self, phone=None):
        mqtt = AcknowledgingMqtt()
        bridge = CoreIotBridge(CoreIotSettings("test.invalid", 1883, "test", False, None),
                               DEVICES, self.state, mqtt, phone)
        bridge.start()
        self.addCleanup(bridge.close)
        wait_for(lambda: self.state.snapshot()["cloud"] == "online")
        return mqtt

    def start_phone(self):
        calls = []
        class FakePhone(BaseHTTPRequestHandler):
            measuring = False

            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path.startswith("/control?cmd="):
                    calls.append(self.path)
                    FakePhone.measuring = self.path.endswith("start")
                    data = {"result": True}
                else:
                    data = {"status": {"measuring": self.measuring, "session": "test"},
                            "buffer": {k: {"buffer": [v]} for k, v in zip(
                                ("acc_time", "accX", "accY", "accZ"), (monotonic() % 1000, 1, 2, 3))}}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

        server = ThreadingHTTPServer(("127.0.0.1", 0), FakePhone)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.shutdown)
        settings = PhoneSettings(f"http://127.0.0.1:{server.server_port}", PHONE, DEVICES[PHONE], 0.1)
        self.server.phone = PhyphoxWorker(settings, self.state, self.events)
        self.server.phone.start()
        self.addCleanup(self.server.phone.close)
        wait_for(lambda: PHONE in self.state.online_devices())
        return calls

    def test_demo_routes_both_nodes_with_the_same_rpc_id(self):
        self.start_phone()
        board = f"/api/v1/devices/{BOARD}"
        sample = {"temperature_c": 35.0, "humidity_pct": 80.0, "led_on": False,
                  "anomaly_score": 0.625, "inference_us": 321}
        self.assertEqual(self.request("POST", board + "/telemetry", sample, board=True)[0], 202)
        mqtt = self.connect_bridge(self.server.phone)
        uploads = wait_for(lambda: next((d for t, d, _ in mqtt.records
                                        if t == TELEMETRY_TOPIC and set(d) == set(DEVICES)), None))
        self.assertEqual(uploads[BOARD][0]["values"], sample)
        self.assertEqual(uploads[PHONE][0]["values"], {"measuring": False})
        mqtt.inject_rpc(PHONE, 42, "setMeasuring", True)
        mqtt.inject_rpc(BOARD, 42, "setLed", {"enabled": True})
        wait_for(self.state.next_command)
        _, cmd = self.request("GET", board + "/commands/next", board=True)
        self.assertEqual(cmd["params"], {"enabled": True})
        ack = board + "/commands/" + cmd["id"] + "/ack"
        self.assertEqual(self.request("POST", ack, {"ok": True, "led_on": True}, board=True)[0], 200)
        replies = {}
        def collect():
            for topic, data, _ in mqtt.records:
                if topic == "v1/gateway/rpc":
                    replies[data["device"], data["id"]] = data["data"]
            return len(replies) == 2
        wait_for(collect)
        self.assertTrue(replies[BOARD, 42]["led_on"])
        self.assertTrue(replies[PHONE, 42]["measuring"])
        wait_for(lambda: any(t == TELEMETRY_TOPIC and any(
            item["values"].get("acc_y") == 2 for item in d.get(PHONE, []))
            for t, d, _ in mqtt.records))

    def test_phone_paused_start_stop_and_duplicate_rpc(self):
        calls = self.start_phone()
        mqtt = self.connect_bridge(self.server.phone)

        def replies():
            return [d for t, d, _ in mqtt.records if t == "v1/gateway/rpc"]

        for index, (rpc_id, enabled) in enumerate([(0, True), (0, True), (1, False)], 1):
            mqtt.inject_rpc(PHONE, rpc_id, "setMeasuring", enabled)
            wait_for(lambda: len(replies()) == index)
            reply = replies()[-1]
            self.assertEqual((reply["device"], reply["id"]), (PHONE, rpc_id))
            self.assertTrue(reply["data"]["success"])
            self.assertIs(reply["data"]["measuring"], enabled)
            wait_for(lambda: self.state.snapshot()["devices"][PHONE]["sample"]["values"]["measuring"] is enabled)
        self.assertEqual(calls, ["/control?cmd=start", "/control?cmd=stop"])
        mqtt.inject_rpc(PHONE, 2, "setLed", True)
        mqtt.inject_rpc(BOARD, 3, "setMeasuring", True)
        wait_for(lambda: len(replies()) == 5)
        self.assertTrue(all(d["data"]["error"] == "unsupported_method" for d in replies()[-2:]))
        self.assertIsNone(self.state.next_command())

    def test_local_phone_control_requires_boolean_and_confirmation(self):
        path = "/api/local/phone"
        data = {"method": "setMeasuring", "params": True}
        self.assertEqual(self.request("POST", path, data)[0], 409)
        calls = self.start_phone()
        self.assertEqual(self.request("POST", path, dict(data, params="true"))[0], 400)
        self.assertEqual(calls, [])
        status, reply = self.request("POST", path, data)
        self.assertEqual(status, 200)
        self.assertTrue(reply["measuring"])
        self.assertEqual(calls, ["/control?cmd=start"])

    def test_config_keeps_software_usable_locally_without_cloud(self):
        template = Path("gateway/config.example.toml").read_text(encoding="utf-8")
        path = Path(self.temp.name) / "settings.toml"
        path.write_text(template.replace('token = ""', f'token = "{TOKEN}"', 1), encoding="utf-8")
        settings = load_settings(path)
        self.assertEqual(settings.board_id, BOARD)
        self.assertIsNone(settings.coreiot)
        self.assertEqual(settings.event_database.parent, path.parent)

    def test_board_inference_requires_a_valid_score_and_latency_pair(self):
        path = f"/api/v1/devices/{BOARD}/telemetry"
        sample = {"temperature_c": 26.4, "humidity_pct": 58.2, "led_on": False}
        for invalid in ({"anomaly_score": 0.5}, {"inference_us": 42},
                        {"anomaly_score": True, "inference_us": 42},
                        {"anomaly_score": 1.01, "inference_us": 42},
                        {"anomaly_score": 0, "inference_us": -1}):
            self.assertEqual(self.request("POST", path, sample | invalid, board=True)[0], 400)
        self.assertFalse(self.state.online_devices())

    def test_device_auth_validation_and_dashboard_assets(self):
        path = f"/api/v1/devices/{BOARD}/telemetry"
        status, _ = self.request("POST", path, {"temperature_c": 26.4, "humidity_pct": 58.2, "led_on": False})
        self.assertEqual(status, 401)
        status, _ = self.request("POST", path, {"temperature_c": True, "humidity_pct": 58.2, "led_on": False}, board=True)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", path, {"temperature_c": 26.4, "humidity_pct": 101, "led_on": False}, board=True)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", path, {"temperature_c": 10 ** 400, "humidity_pct": 58.2, "led_on": False}, board=True)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", path, {"light_raw": 600, "led_on": False}, board=True)
        self.assertEqual(status, 400)
        status, _ = self.request("POST", path, {"temperature_c": 26.4, "humidity_pct": 58.2, "led_on": False}, board=True)
        self.assertEqual(status, 202)
        status, state = self.request("GET", "/api/local/state")
        self.assertEqual(status, 200)
        self.assertTrue(state["devices"][BOARD]["online"])
        self.assertEqual(state["devices"][BOARD]["sample"]["values"]["temperature_c"], 26.4)
        self.assertEqual(state["devices"][BOARD]["sample"]["values"]["humidity_pct"], 58.2)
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

    def test_coreiot_multi_device_telemetry_and_rpc_roundtrip(self):
        self.state.record(PHONE, {"acc_x": 0.3})
        self.state.record(BOARD, {"temperature_c": 26.4, "humidity_pct": 58.2, "led_on": False})
        mqtt = self.connect_bridge()
        batch = wait_for(lambda: next(
            (data for topic, data, qos in mqtt.records
             if topic == "v1/gateway/telemetry" and set(data) == set(DEVICES) and qos == 1), None))
        self.assertEqual(batch[BOARD][0]["values"]["temperature_c"], 26.4)
        self.assertEqual(batch[PHONE][0]["values"]["acc_x"], 0.3)
        announces = [data["device"] for topic, data, _ in mqtt.records if topic == "v1/gateway/connect"]
        self.assertEqual(announces, list(DEVICES))

        mqtt.inject_rpc(BOARD, 31, params=True)
        command = wait_for(self.state.next_command)
        self.assertFalse(any(topic == "v1/gateway/rpc" for topic, _, _ in mqtt.records))
        ack_path = f"/api/v1/devices/{BOARD}/commands/{command['id']}/ack"
        self.assertEqual(self.request("POST", ack_path, {"ok": True, "led_on": True}, board=True)[0], 200)
        reply = wait_for(lambda: next(
            (data for topic, data, _ in mqtt.records if topic == "v1/gateway/rpc" and data["id"] == 31),
            None))
        self.assertEqual(reply["device"], BOARD)
        self.assertTrue(reply["data"]["success"])
        mqtt.inject_rpc(BOARD, 31, params=True)
        wait_for(lambda: sum(topic == "v1/gateway/rpc" and data["id"] == 31
                             for topic, data, _ in mqtt.records) == 2)
        self.assertIsNone(self.state.next_command())
        mqtt.inject_rpc(BOARD, 32, params=False)
        expired = wait_for(lambda: next(
            (data for topic, data, _ in mqtt.records if topic == "v1/gateway/rpc" and data["id"] == 32),
            None), timeout=3)
        self.assertEqual(expired["data"], {"success": False, "error": "device_timeout"})

    def test_coreiot_synchronizes_presence_on_the_same_mqtt_connection(self):
        clock = SimpleNamespace(now=0.0)
        self.state.clock = lambda: clock.now
        mqtt = self.connect_bridge()

        def presence():
            return [(topic, data["device"]) for topic, data, _ in mqtt.records
                    if topic in (CONNECT_TOPIC, DISCONNECT_TOPIC)]

        self.assertEqual(presence(), [])
        self.state.record(BOARD, {"temperature_c": 26.4, "humidity_pct": 58.2})
        wait_for(lambda: presence() == [(CONNECT_TOPIC, BOARD)])
        self.assertTrue(self.state.snapshot()["devices"][BOARD]["online"])

        clock.now = self.state.offline_timeout
        self.assertFalse(self.state.snapshot()["devices"][BOARD]["online"])
        wait_for(lambda: presence() == [(CONNECT_TOPIC, BOARD), (DISCONNECT_TOPIC, BOARD)])
        self.state.record(BOARD, {"temperature_c": 25.9, "humidity_pct": 59.0})
        wait_for(lambda: presence() == [
            (CONNECT_TOPIC, BOARD), (DISCONNECT_TOPIC, BOARD), (CONNECT_TOPIC, BOARD),
        ])
        self.assertTrue(mqtt.connected.is_set())

        self.doCleanups()
        self.assertEqual(presence(), [
            (CONNECT_TOPIC, BOARD), (DISCONNECT_TOPIC, BOARD),
            (CONNECT_TOPIC, BOARD), (DISCONNECT_TOPIC, BOARD),
        ])

    def test_coreiot_keeps_stale_samples_queued_without_blocking_a_live_node(self):
        clock = SimpleNamespace(now=0.0)
        self.state.clock = lambda: clock.now
        original_timestamp = self.state.record(BOARD, {"temperature_c": 26.4, "humidity_pct": 58.2})
        clock.now = self.state.offline_timeout
        self.state.record(PHONE, {"acc_x": 0.3})
        mqtt = self.connect_bridge()

        def telemetry():
            return [data for topic, data, _ in mqtt.records if topic == TELEMETRY_TOPIC]

        first = wait_for(lambda: next(iter(telemetry()), None))
        self.assertEqual(set(first), {PHONE})
        self.assertEqual([data["device"] for topic, data, _ in mqtt.records
                          if topic == CONNECT_TOPIC], [PHONE])
        wait_for(lambda: self.state.snapshot()["queued_samples"] == 1)

        self.state.record(BOARD, {"temperature_c": 25.9, "humidity_pct": 59.0})
        recovered = wait_for(lambda: next((batch[BOARD] for batch in telemetry()
                                           if BOARD in batch), None))
        self.assertEqual([sample["values"]["temperature_c"] for sample in recovered], [26.4, 25.9])
        self.assertEqual(recovered[0]["ts"], original_timestamp)
        wait_for(lambda: self.state.snapshot()["queued_samples"] == 0)

    def test_coreiot_reconciles_announcements_after_mqtt_reconnect(self):
        clock = SimpleNamespace(now=0.0)
        self.state.clock = lambda: clock.now
        self.state.record(BOARD, {"temperature_c": 26.4, "humidity_pct": 58.2})
        self.state.record(PHONE, {"acc_x": 0.3})
        mqtt = self.connect_bridge()

        def presence():
            return [(topic, data["device"]) for topic, data, _ in mqtt.records
                    if topic in (CONNECT_TOPIC, DISCONNECT_TOPIC)]

        self.assertEqual(presence(), [(CONNECT_TOPIC, BOARD), (CONNECT_TOPIC, PHONE)])
        mqtt.disconnect()
        clock.now = self.state.offline_timeout
        self.state.record(PHONE, {"acc_x": 0.4})
        mqtt.loop_start()
        wait_for(lambda: presence() == [
            (CONNECT_TOPIC, BOARD), (CONNECT_TOPIC, PHONE),
            (DISCONNECT_TOPIC, BOARD), (CONNECT_TOPIC, PHONE),
        ])

    def test_detector_uploads_and_persists_motion_transitions(self):
        mqtt = self.connect_bridge()
        detector = MotionDetector()
        worker = PhyphoxWorker(PhoneSettings("http://localhost", PHONE, DEVICES[PHONE], 0.2),
                               self.state, self.events)
        count = WINDOW_SAMPLES * (CALIBRATION_WINDOWS + 4)
        for index in range(count):
            window = index // WINDOW_SAMPLES
            x = 1.5 if CALIBRATION_WINDOWS <= window < CALIBRATION_WINDOWS + 2 else 0.05
            worker._ingest(detector, index / 5.0, x, 0.0, 0.0)
        recent = EventStore(self.db).recent()
        self.assertEqual([event["kind"] for event in recent], ["motion_cleared", "motion_started"])
        self.assertGreater(recent[1]["threshold"], 0.25)
        self.assertEqual(self.request("GET", "/api/local/events")[1]["events"], recent)
        wait_for(lambda: any(topic == "v1/gateway/telemetry"
                             and any(sample["values"].get("motion_event") == "motion_started"
                                     for sample in data.get(PHONE, []))
                             for topic, data, _ in mqtt.records))

    def test_phyphox_uses_current_values_and_waits_for_full_axes(self):
        buffers = {key: {"buffer": [0, value]}
                   for key, value in zip(("acc_time", "accX", "accY", "accZ"), (1.2, 2, 3, 4))}
        payload = {"status": {"measuring": True, "session": "trial1"}, "buffer": buffers}
        self.assertEqual(parse_sample(payload), ("trial1", 1.2, 2, 3, 4))
        buffers["accY"]["buffer"] = []
        self.assertIsNone(parse_sample(payload))
        payload["status"]["measuring"] = False
        self.assertIsNone(parse_sample(payload))


if __name__ == "__main__":
    unittest.main()
