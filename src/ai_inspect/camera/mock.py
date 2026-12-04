from __future__ import annotations

import time

import numpy as np

from .base import Camera, CameraError, Frame


class MockCamera(Camera):
    """Synthetic frames; each grab differs (counter encoded in pixels)."""

    def __init__(self, camera_id: str = "mock", width: int = 64, height: int = 48):
        self._camera_id = camera_id
        self.width, self.height = width, height
        self.is_open = False
        self.grab_count = 0
        self.flush_count = 0

    @property
    def camera_id(self) -> str:
        return self._camera_id

    def open(self) -> None:
        self.is_open = True

    def close(self) -> None:
        self.is_open = False

    def flush(self) -> None:
        if not self.is_open:
            raise CameraError("camera not open")
        self.flush_count += 1

    def grab(self) -> Frame:
        if not self.is_open:
            raise CameraError("camera not open")
        img = np.full((self.height, self.width, 3), self.grab_count % 256, np.uint8)
        self.grab_count += 1
        return Frame(image=img, timestamp=time.time(), camera_id=self.camera_id)
