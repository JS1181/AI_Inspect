"""Turntable interface (docs/contracts.md)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class TurntableError(Exception):
    """Connection lost or motion timeout."""


@dataclass(frozen=True)
class PoseResult:
    commanded_deg: float
    reported_deg: float | None = None  # None if hardware gives no feedback


class Turntable(ABC):
    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def home(self) -> None:
        """Move to 0 deg reference."""

    @abstractmethod
    def rotate_to(self, deg: float) -> PoseResult:
        """Absolute move, blocks until motion complete. deg in [0, 360)."""

    @abstractmethod
    def tilt_to(self, deg: float) -> PoseResult:
        """Absolute tilt, blocks until motion complete. deg in [-30, 30].

        Independent of rotation; reported_deg is None if the hardware gives no feedback."""

    @abstractmethod
    def tilt_home(self) -> None:
        """Tilt to 0 deg."""
