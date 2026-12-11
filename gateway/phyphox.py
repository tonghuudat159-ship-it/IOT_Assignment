"""Poll the phone and publish live readings and inferred motion transitions."""

import json
import logging
import sqlite3
from threading import Event, Thread
from time import monotonic
from urllib.request import ProxyHandler, build_opener

from .motion import CALIBRATION_WINDOWS, MotionDetector

LOG = logging.getLogger(__name__)
BUFFERS = ("acc_time", "accX", "accY", "accZ")


def parse_sample(payload):
    try:
        status = payload["status"]
        if status["measuring"] is not True:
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
        self._stop = Event()
        self._thread = Thread(target=self._run, name="phyphox-poll", daemon=True)

    def start(self):
        self._thread.start()

    def close(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(4)

    def _read(self):
        with self._opener.open(self._url, timeout=2) as response:
            raw = response.read(65_537)
        if len(raw) > 65_536:
            raise ValueError("phyphox response too large")
        return parse_sample(json.loads(raw))

    def _run(self):
        detector = MotionDetector()
        last_time = None
        last_session = None
        last_fresh = None
        was_reachable = None
        while not self._stop.is_set():
            try:
                sample = self._read()
                if was_reachable is not True:
                    LOG.info("phyphox endpoint reachable")
                    was_reachable = True
                if sample is None:
                    self.state.set_motion_status(status="waiting for measurement")
                else:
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
            self._stop.wait(self.settings.interval if was_reachable else 1)

    def _ingest(self, detector, relative_time, x, y, z):
        values = {"acc_x": x, "acc_y": y, "acc_z": z, "phone_elapsed_s": relative_time}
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
