"""Camera interface (docs/contracts.md)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


class CameraError(Exception):
    pass


@dataclass(frozen=True)
class Frame:
    image: np.ndarray  # BGR uint8
    timestamp: float
    camera_id: str


class Camera(ABC):
    camera_id: str

    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def flush(self) -> None:
        """Discard buffered frames."""

    @abstractmethod
    def grab(self) -> Frame: ...
