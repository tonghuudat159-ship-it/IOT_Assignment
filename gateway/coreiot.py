"""Bridge the local device registry to the CoreIOT MQTT Gateway API."""

import json
import logging
import queue
from concurrent.futures import Future
from threading import Event, Thread
from time import monotonic

from .state import CommandError, parse_led_request

LOG = logging.getLogger(__name__)
CONNECT_TOPIC = "v1/gateway/connect"
DISCONNECT_TOPIC = "v1/gateway/disconnect"
TELEMETRY_TOPIC = "v1/gateway/telemetry"
RPC_TOPIC = "v1/gateway/rpc"


class CoreIotBridge:
    def __init__(self, settings, devices, state, client, phone=None):
        self.phone = phone
        self._phone_replies = {}
        self.settings = settings
        self.devices = devices
        self.state = state
        self.client = client
        self.client.on_connect = self._on_connect
        self.client.on_subscribe = self._on_subscribe
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self._stop = Event()
        self._subscribed = Event()
        self._generation = 0
        self._announced_devices = {}
        self._requests = queue.Queue(maxsize=64)
        self._pending = {}
        self._thread = Thread(target=self._run, name="coreiot-bridge", daemon=True)

    def start(self):
        self.client.connect_async(self.settings.host, self.settings.port, keepalive=30)
        self.client.loop_start()
        self._thread.start()

    def close(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(self.settings.publish_timeout + 1)
        try:
            if not self._thread.is_alive() and self._subscribed.is_set():
                generation = self._generation
                for device in self._announced_devices:
                    if not self._publish(DISCONNECT_TOPIC, {"device": device}, generation):
                        break
        finally:
            self.client.disconnect()
            self.client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason, properties):
        self._subscribed.clear()
        if reason.is_failure:
            self.state.set_cloud_status("connection refused")
            LOG.warning("CoreIOT rejected the MQTT connection (%s)", reason)
            return
        self._generation += 1
        self.state.set_cloud_status("subscribing")
        result, _ = client.subscribe(RPC_TOPIC, qos=1)
        if result != 0:
            self.state.set_cloud_status("subscription failed")
            client.disconnect()

    def _on_subscribe(self, client, userdata, message_id, reasons, properties):
        if reasons and all(not reason.is_failure for reason in reasons):
            self._subscribed.set()
        else:
            self.state.set_cloud_status("subscription refused")
            LOG.warning("CoreIOT did not grant the RPC subscription")

    def _on_disconnect(self, client, userdata, flags, reason, properties):
        self._subscribed.clear()
        if not self._stop.is_set():
            self.state.set_cloud_status("reconnecting")

    def _on_message(self, client, userdata, message):
        if message.topic != RPC_TOPIC or len(message.payload) > 4096:
            return
        try:
            self._requests.put_nowait(message.payload)
        except queue.Full:
            LOG.warning("CoreIOT RPC queue full")

    def _is_current_session(self, generation):
        return self._subscribed.is_set() and self._generation == generation

    def _publish(self, topic, payload, generation):
        if not self._is_current_session(generation):
            return False
        try:
            message = self.client.publish(topic, json.dumps(payload, allow_nan=False), qos=1)
            if message.rc != 0:
                return False
            message.wait_for_publish(timeout=self.settings.publish_timeout)
            return message.is_published() and self._is_current_session(generation)
        except (OSError, RuntimeError, ValueError):
            return False

    def _sync_presence(self, generation):
        online = self.state.online_devices()
        for device, profile in self.devices.items():
            if self._stop.is_set():
                return False
            announced_generation = self._announced_devices.get(device)
            if device in online and announced_generation != generation:
                if not self._publish(CONNECT_TOPIC, {"device": device, "type": profile}, generation):
                    return False
                self._announced_devices[device] = generation
                LOG.info("CoreIOT downstream device connected: %s", device)
            if device not in online and announced_generation is not None:
                if not self._publish(DISCONNECT_TOPIC, {"device": device}, generation):
                    return False
                del self._announced_devices[device]
                LOG.info("CoreIOT downstream device disconnected: %s", device)
        return self._is_current_session(generation)

    def _accept_requests(self):
        for _ in range(16):
            if len(self._pending) >= 64:
                return
            try:
                raw = self._requests.get_nowait()
            except queue.Empty:
                return
            try:
                self._accept_request(json.loads(raw))
            except (ValueError, RecursionError):
                LOG.warning("Ignored malformed CoreIOT RPC")

    def _accept_request(self, request):
        device = request.get("device") if isinstance(request, dict) else None
        data = request.get("data") if isinstance(request, dict) else None
        if not isinstance(device, str) or device not in self.devices or not isinstance(data, dict):
            return
        rpc_id = data.get("id")
        if type(rpc_id) is not int or rpc_id < 0:
            return
        key = (device, rpc_id)
        if key in self._pending:
            return
        try:
            if device == self.state.phone_id and self.phone:
                now = monotonic()
                self._phone_replies = {k: v for k, v in self._phone_replies.items()
                                       if now - v[1] < 120}
                if key not in self._phone_replies:
                    if len(self._phone_replies) >= 100:
                        del self._phone_replies[next(iter(self._phone_replies))]
                    self._phone_replies[key] = (self.phone.control(data), now)
                future, _ = self._phone_replies[key]
                self._pending[key] = (future, None, now)
                return
            if device != self.state.board_id:
                raise CommandError("device_not_controllable")
            command = self.state.submit(parse_led_request(data), rpc_id=rpc_id)
            self._pending[key] = (command["id"], None, monotonic())
        except CommandError as error:
            self._pending[key] = (None, error.code, monotonic())

    def _reply(self, generation):
        for key, (pending, error, queued_at) in list(self._pending.items()):
            if self._stop.is_set():
                return
            if monotonic() - queued_at > 30:
                del self._pending[key]
                LOG.warning("Discarded expired CoreIOT RPC response")
                continue
            phone_request = isinstance(pending, Future)
            command = self.state.command(pending) if isinstance(pending, str) else None
            if command and command["status"] == "pending":
                continue
            if phone_request:
                if not pending.done():
                    continue
                response = pending.result()
            elif command and command["status"] == "succeeded":
                response = {"success": True, "led_on": command["led_on"],
                            "duration_ms": command["duration_ms"]}
            else:
                failure = error or (command["error"] if command else "command_unavailable")
                response = {"success": False, "error": failure}
            device, rpc_id = key
            if not self._publish(RPC_TOPIC, {"device": device, "id": rpc_id, "data": response},
                                 generation):
                self.state.set_cloud_status("publish pending")
                return
            LOG.info("RPC device=%s id=%s command=%s response=%s", device, rpc_id,
                     "setMeasuring" if phone_request else pending, response)
            del self._pending[key]
            self.state.set_cloud_status("online")

    def _run(self):
        while not self._stop.wait(0.15):
            if not self._subscribed.is_set():
                continue
            generation = self._generation
            if not self._sync_presence(generation):
                if self._is_current_session(generation):
                    self.state.set_cloud_status("presence pending")
                self._stop.wait(0.8)
                continue
            self.state.set_cloud_status("online")
            self._accept_requests()
            self._reply(generation)
            eligible = {device for device in self.state.online_devices()
                        if self._announced_devices.get(device) == generation}
            sample_ids, batch = self.state.telemetry_batch(eligible)
            if batch and not self._stop.is_set():
                if self._publish(TELEMETRY_TOPIC, batch, generation):
                    self.state.confirm_telemetry(sample_ids)
                    self.state.set_cloud_status("online")
                else:
                    self.state.set_cloud_status("publish pending")
                    self._stop.wait(0.8)


def create_bridge(settings, devices, state, phone=None):
    try:
        import paho.mqtt.client as mqtt
    except ImportError as error:
        raise ValueError("Install gateway/requirements.txt to enable CoreIOT") from error
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
    client.username_pw_set(settings.token)
    client.reconnect_delay_set(min_delay=1, max_delay=15)
    client.max_queued_messages_set(32)
    if settings.tls_enabled:
        client.tls_set(ca_certs=str(settings.ca_file) if settings.ca_file else None)
    return CoreIotBridge(settings, devices, state, client, phone)
