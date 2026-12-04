from __future__ import annotations

import time

from .base import Camera, CameraError, Frame


class OpenCVCamera(Camera):
    """Webcam via cv2.VideoCapture (DirectShow/MSMF on Windows, V4L2 on Linux)."""

    def __init__(self, index: int = 0, camera_id: str | None = None,
                 flush_reads: int = 5, width: int | None = None, height: int | None = None):
        self.index = index
        self._camera_id = camera_id or f"opencv:{index}"
        self.flush_reads = flush_reads
        self.width, self.height = width, height
        self._cap = None

    @property
    def camera_id(self) -> str:
        return self._camera_id

    def open(self) -> None:
        import cv2
        cap = cv2.VideoCapture(self.index)
        if not cap.isOpened():
            cap.release()
            raise CameraError(f"cannot open camera {self.index}")
        if self.width:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        if self.height:
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        # Ask for a minimal driver buffer; not honoured by all backends, hence flush().
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _need_cap(self):
        if self._cap is None:
            raise CameraError("camera not open")
        return self._cap

    def flush(self) -> None:
        """Read and drop flush_reads frames so grab() returns a fresh one."""
        cap = self._need_cap()
        for _ in range(self.flush_reads):
            cap.grab()

    def grab(self) -> Frame:
        ok, img = self._need_cap().read()
        if not ok or img is None:
            raise CameraError("frame read failed")
        return Frame(image=img, timestamp=time.time(), camera_id=self.camera_id)
