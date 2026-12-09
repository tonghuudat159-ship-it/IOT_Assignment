"""Coordinate device samples and acknowledged commands."""

from collections import deque
from dataclasses import dataclass
from itertools import islice
from threading import Lock
from time import monotonic, time_ns
from uuid import uuid4


class CommandError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def parse_led_request(payload):
    if not isinstance(payload, dict) or payload.get("method") != "setLed":
        raise CommandError("unsupported_method")
    params = payload.get("params")
    enabled = params.get("enabled") if isinstance(params, dict) else params
    if type(enabled) is not bool:
        raise CommandError("invalid_params")
    return enabled


@dataclass
class Command:
    id: str
    enabled: bool
    created_at: float
    rpc_id: int | None
    status: str = "pending"
    error: str | None = None
    led_on: bool | None = None
    duration_ms: int | None = None

    def view(self):
        return {
            "id": self.id, "method": "setLed", "enabled": self.enabled,
            "status": self.status, "led_on": self.led_on, "error": self.error,
            "duration_ms": self.duration_ms,
            "source": "cloud" if self.rpc_id is not None else "local",
        }


class GatewayState:
    def __init__(self, board_id, phone_id, command_timeout, offline_timeout, cloud_enabled,
                 clock=monotonic):
        self.board_id = board_id
        self.phone_id = phone_id
        self.command_timeout = command_timeout
        self.offline_timeout = offline_timeout
        self.cloud_enabled = cloud_enabled
        self.clock = clock
        self._lock = Lock()
        self._samples = {}
        self._commands = deque()
        self._outbox = deque(maxlen=1000)
        self._dropped = 0
        self._next_sample_id = 0
        self._cloud_status = "connecting" if cloud_enabled else "disabled"
        self._motion = {"status": "waiting" if phone_id else "disabled"}

    def _expire(self, now):
        for command in self._commands:
            if command.status == "pending" and now - command.created_at >= self.command_timeout:
                command.status = "expired"
                command.error = "device_timeout"
                command.duration_ms = round((now - command.created_at) * 1000)

    def record(self, device, values):
        with self._lock:
            now = self.clock()
            timestamp = time_ns() // 1_000_000
            previous = self._samples.get(device)
            if previous:
                timestamp = max(timestamp, previous[1]["ts"] + 1)
            sample = {"ts": timestamp, "values": dict(values)}
            self._samples[device] = (now, sample)
            if self.cloud_enabled:
                if len(self._outbox) == self._outbox.maxlen:
                    self._dropped += 1
                self._next_sample_id += 1
                self._outbox.append((self._next_sample_id, device, sample))
            return timestamp

    def _is_fresh(self, entry, now):
        return entry is not None and now - entry[0] < self.offline_timeout

    def online_devices(self):
        with self._lock:
            now = self.clock()
            return {device for device, entry in self._samples.items() if self._is_fresh(entry, now)}

    def telemetry_batch(self, devices):
        with self._lock:
            batch = {}
            sample_ids = set()
            eligible = (entry for entry in self._outbox if entry[1] in devices)
            for sample_id, device, sample in islice(eligible, 25):
                batch.setdefault(device, []).append(sample)
                sample_ids.add(sample_id)
            return sample_ids, batch

    def confirm_telemetry(self, sample_ids):
        with self._lock:
            self._outbox = deque(
                (entry for entry in self._outbox if entry[0] not in sample_ids),
                maxlen=self._outbox.maxlen,
            )

    def set_cloud_status(self, status):
        with self._lock:
            self._cloud_status = status

    def set_motion_status(self, **details):
        with self._lock:
            self._motion = details

    def submit(self, enabled, rpc_id=None):
        with self._lock:
            now = self.clock()
            self._expire(now)
            if rpc_id is not None:
                for command in self._commands:
                    if command.rpc_id == rpc_id and now - command.created_at < 120:
                        return command.view()
            if sum(command.status == "pending" for command in self._commands) >= 8:
                raise CommandError("command_queue_full")
            if len(self._commands) >= 100:
                oldest_completed = next(
                    item for item in reversed(self._commands) if item.status != "pending"
                )
                self._commands.remove(oldest_completed)
            command = Command(uuid4().hex, enabled, now, rpc_id)
            self._commands.appendleft(command)
            return command.view()

    def next_command(self):
        with self._lock:
            self._expire(self.clock())
            for command in reversed(self._commands):
                if command.status == "pending":
                    return command.view()
            return None

    def acknowledge(self, command_id, payload):
        if not isinstance(payload, dict) or type(payload.get("ok")) is not bool:
            raise CommandError("invalid_ack")
        is_success = payload["ok"]
        led_on = payload.get("led_on")
        if is_success and type(led_on) is not bool:
            raise CommandError("invalid_ack")
        if not is_success:
            led_on = None
        with self._lock:
            now = self.clock()
            self._expire(now)
            command = next((item for item in self._commands if item.id == command_id), None)
            if command is None:
                raise CommandError("unknown_command")
            if command.status == "expired":
                raise CommandError("device_timeout")
            if is_success and led_on != command.enabled:
                raise CommandError("state_mismatch")
            status = "succeeded" if is_success else "failed"
            if command.status == "pending":
                command.status = status
                command.led_on = led_on
                command.error = None if is_success else "device_rejected"
                command.duration_ms = round((now - command.created_at) * 1000)
            elif command.status != status:
                raise CommandError("ack_conflict")
            return command.view()

    def command(self, command_id):
        with self._lock:
            self._expire(self.clock())
            return next((item.view() for item in self._commands if item.id == command_id), None)

    def snapshot(self):
        with self._lock:
            now = self.clock()
            self._expire(now)
            devices = {}
            for device in (self.board_id, self.phone_id):
                if device is None:
                    continue
                entry = self._samples.get(device)
                devices[device] = {
                    "online": self._is_fresh(entry, now),
                    "sample": entry[1] if entry else None,
                }
            return {
                "board_id": self.board_id, "phone_id": self.phone_id,
                "devices": devices, "cloud": self._cloud_status,
                "queued_samples": len(self._outbox), "dropped_samples": self._dropped,
                "motion": dict(self._motion),
                "commands": [command.view() for command in list(self._commands)[:12]],
            }
