from __future__ import annotations

import random

from .base import PoseResult, Turntable, TurntableError


class MockTurntable(Turntable):
    """Instant turntable. jitter_deg > 0 adds uniform +/- noise to reported pose."""

    def __init__(self, jitter_deg: float = 0.0, seed: int | None = None):
        self.jitter_deg = jitter_deg
        self._rng = random.Random(seed)
        self.connected = False
        self.pose_deg = 0.0
        self.tilt_deg = 0.0
        self.calls: list[tuple[str, float | None]] = []

    def connect(self) -> None:
        self.connected = True

    def close(self) -> None:
        self.connected = False

    def _require(self) -> None:
        if not self.connected:
            raise TurntableError("not connected")

    def home(self) -> None:
        self._require()
        self.calls.append(("home", None))
        self.pose_deg = 0.0

    def rotate_to(self, deg: float) -> PoseResult:
        self._require()
        if not 0 <= deg < 360:
            raise ValueError(f"deg {deg} outside [0,360)")
        self.calls.append(("rotate_to", deg))
        self.pose_deg = deg
        reported = deg + self._rng.uniform(-self.jitter_deg, self.jitter_deg)
        return PoseResult(commanded_deg=deg, reported_deg=reported)

    def tilt_to(self, deg: float) -> PoseResult:
        self._require()
        if not -30 <= deg <= 30:
            raise ValueError(f"tilt {deg} outside [-30,30]")
        self.calls.append(("tilt_to", deg))
        self.tilt_deg = deg
        reported = deg + self._rng.uniform(-self.jitter_deg, self.jitter_deg)
        return PoseResult(commanded_deg=deg, reported_deg=reported)

    def tilt_home(self) -> None:
        self._require()
        self.calls.append(("tilt_home", None))
        self.tilt_deg = 0.0
