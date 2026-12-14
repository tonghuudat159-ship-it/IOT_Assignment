"""Poll the phone and publish live readings and inferred motion transitions."""

import json
import logging
import sqlite3
from concurrent.futures import Future
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import monotonic
from urllib.request import ProxyHandler, build_opener

from .motion import CALIBRATION_WINDOWS, MotionDetector
from .state import CommandError

LOG = logging.getLogger(__name__)
BUFFERS = ("acc_time", "accX", "accY", "accZ")


def parse_sample(payload):
    try:
        status = payload["status"]
        if type(status["measuring"]) is not bool:
            raise TypeError("Expected a boolean measuring state")
        if not status["measuring"]:
            return None
        buffers = [payload["buffer"][key]["buffer"] for key in BUFFERS]
        if any(not isinstance(buffer, list) for buffer in buffers):
            raise TypeError("Expected sample arrays")
        if any(not buffer for buffer in buffers):
            return None
        values = tuple(buffer[-1] for buffer in buffers)
    except (KeyError, TypeError):
        raise ValueError("Expected the phyphox Acceleration (without g) experiment") from None
    if any(type(value) not in (float, int) for value in values):
        return None
    sample_time, x, y, z = values
    if not 0 <= sample_time < 1e9 or any(not -200 <= axis <= 200 for axis in (x, y, z)):
        raise ValueError("Invalid acceleration sample")
    return status.get("session"), sample_time, x, y, z


class PhyphoxWorker:
    def __init__(self, settings, state, events):
        self.settings = settings
        self.state = state
        self.events = events
        self._opener = build_opener(ProxyHandler({}))
        self._url = settings.url + "/get?" + "&".join(BUFFERS)
        self._controls = Queue(maxsize=1)
        self._stop = Event()
        self._thread = Thread(target=self._run, name="phyphox-poll", daemon=True)

    def start(self):
        self._thread.start()

    def close(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(4)

    def control(self, data):
        if data.get("method") != "setMeasuring":
            raise CommandError("unsupported_method")
        enabled = data.get("params")
        if type(enabled) is not bool:
            raise CommandError("invalid_params")
        result = Future()
        try:
            self._controls.put_nowait((enabled, result, monotonic()))
        except Full:
            raise CommandError("phone_busy") from None
        return result

    def _fetch(self, url, timeout=2):
        with self._opener.open(url, timeout=timeout) as response:
            raw = response.read(65_537)
        if len(raw) > 65_536:
            raise ValueError("phyphox response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Invalid phyphox response")
        return data

    def _handle_control(self, enabled, result, started):
        if not result.set_running_or_notify_cancel():
            return
        action = "start" if enabled else "stop"
        error = "device_timeout"
        try:
            if monotonic() - started < 3:
                reply = self._fetch(self.settings.url + "/control?cmd=" + action, timeout=1)
                if reply.get("result") is not True:
                    error = "device_rejected"
                else:
                    error = "state_mismatch"
                    while monotonic() - started < 4 and not self._stop.is_set():
                        status = self._fetch(self.settings.url + "/get", timeout=1).get("status")
                        if isinstance(status, dict) and status.get("measuring") is enabled:
                            result.set_result({"success": True, "measuring": enabled,
                                               "duration_ms": round((monotonic() - started) * 1000)})
                            return
                        self._stop.wait(0.15)
        except (ValueError, RecursionError, OSError):
            error = "phone_unavailable"
        result.set_result({"success": False, "error": error})

    def _run(self):
        detector = MotionDetector()
        last_time = None
        last_session = None
        last_fresh = None
        last_pause = None
        was_reachable = None
        while not self._stop.is_set():
            try:
                payload = self._fetch(self._url)
                sample = parse_sample(payload)
                if was_reachable is not True:
                    LOG.info("phyphox endpoint reachable")
                    was_reachable = True
                if payload["status"]["measuring"] is False:
                    # A paused, reachable phone must stay routable for the next start RPC.
                    now = monotonic()
                    if last_pause is None or now - last_pause >= 1:
                        self.state.record(self.settings.device_id, {"measuring": False})
                        last_pause = now
                    self.state.set_motion_status(status="paused")
                    if last_time is not None:
                        detector = MotionDetector()
                        last_time = None
                elif sample is None:
                    self.state.set_motion_status(status="waiting for measurement")
                else:
                    last_pause = None
                    session, relative_time, x, y, z = sample
                    now = monotonic()
                    if last_time is not None and (
                        session != last_session or relative_time < last_time
                        or (relative_time != last_time and now - last_fresh > 5)
                    ):
                        detector = MotionDetector()
                        last_time = None
                    if relative_time != last_time:
                        last_time, last_session, last_fresh = relative_time, session, now
                        try:
                            self._ingest(detector, relative_time, x, y, z)
                        except sqlite3.Error:
                            LOG.exception("Could not save the motion event")
                    elif now - last_fresh > 5:
                        self.state.set_motion_status(status="waiting for fresh samples")
            except (OSError, ValueError, RecursionError):
                if was_reachable is not False:
                    LOG.warning("Could not read the phyphox experiment")
                    was_reachable = False
                self.state.set_motion_status(status="phone unavailable")
            try:
                control = self._controls.get(timeout=self.settings.interval if was_reachable else 1)
            except Empty:
                continue
            self._handle_control(*control)

    def _ingest(self, detector, relative_time, x, y, z):
        values = {"measuring": True, "acc_x": x, "acc_y": y, "acc_z": z, "phone_elapsed_s": relative_time}
        reading = detector.add(x, y, z)
        if reading is not None:
            values["motion_rms"] = round(reading.rms, 4)
            if reading.threshold is not None:
                values["motion_threshold"] = round(reading.threshold, 4)
                values["motion_active"] = reading.is_active
            if reading.event:
                values["motion_event"] = reading.event
        timestamp = self.state.record(self.settings.device_id, values)
        if reading is None:
            return
        self.state.set_motion_status(
            status=("calibrating" if reading.threshold is None
                    else "motion detected" if reading.is_active else "baseline"),
            rms=reading.rms, threshold=reading.threshold, active=reading.is_active,
            calibration_windows=reading.calibration_windows,
            target_windows=CALIBRATION_WINDOWS,
        )
        if reading.event:
            self.events.record(timestamp, self.settings.device_id, reading.event,
                               reading.rms, reading.threshold)
            LOG.info("Motion event %s at %s (%s)", reading.event, timestamp, self.settings.device_id)
