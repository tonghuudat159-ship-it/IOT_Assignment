"""Fit a robust model to motion-free acceleration windows and detect changes."""

from dataclasses import dataclass
from math import hypot, sqrt
from statistics import median

WINDOW_SAMPLES = 5
CALIBRATION_WINDOWS = 12
MAD_TO_SIGMA = 1.4826
MIN_MARGIN = 0.25


@dataclass(frozen=True)
class MotionReading:
    rms: float
    threshold: float | None
    is_active: bool
    event: str | None
    calibration_windows: int


class MotionDetector:
    def __init__(self):
        self._samples = []
        self._baseline = []
        self._center = None
        self._threshold = None
        self._is_active = False
        self._quiet_windows = 0

    def add(self, x, y, z):
        self._samples.append(hypot(x, y, z))
        if len(self._samples) < WINDOW_SAMPLES:
            return None
        rms = sqrt(sum(value * value for value in self._samples) / WINDOW_SAMPLES)
        self._samples.clear()

        event = None
        if self._threshold is None:
            self._baseline.append(rms)
            if len(self._baseline) == CALIBRATION_WINDOWS:
                self._center = median(self._baseline)
                mad = median(abs(value - self._center) for value in self._baseline)
                self._threshold = self._center + max(6 * MAD_TO_SIGMA * mad, MIN_MARGIN)
        elif not self._is_active and rms > self._threshold:
            self._is_active = True
            event = "motion_started"
        elif self._is_active:
            clear_threshold = (self._center + self._threshold) / 2
            self._quiet_windows = self._quiet_windows + 1 if rms <= clear_threshold else 0
            if self._quiet_windows >= 2:
                self._is_active = False
                self._quiet_windows = 0
                event = "motion_cleared"
        return MotionReading(rms, self._threshold, self._is_active, event, len(self._baseline))
