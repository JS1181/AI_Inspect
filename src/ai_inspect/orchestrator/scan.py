from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ai_inspect.storage import FrameMeta

log = logging.getLogger(__name__)


@dataclass
class ScanConfig:
    frames: int = 24
    settle_s: float = 0.5
    root: Path = Path("data")


class ScanOrchestrator:
    def __init__(self, turntable, camera, storage, cfg: ScanConfig | None = None):
        self.turntable, self.camera, self.storage = turntable, camera, storage
        self.cfg = cfg or ScanConfig()

    def run(self, device_id: str, session_id: str, stage: str, cycle: int,
            on_progress: Callable[[int, int], None] | None = None) -> str:
        tt, cam, cfg = self.turntable, self.camera, self.cfg
        step = 360.0 / cfg.frames
        scan_id: str | None = None
        connected = False
        try:
            tt.connect()
            connected = True
            cam.open()
            scan_id = self.storage.create_scan(device_id, session_id, stage, cycle, cam.camera_id)
            for i in range(cfg.frames):
                pose = tt.rotate_to(i * step)
                log.info("frame %d commanded=%.2f reported=%s", i, pose.commanded_deg, pose.reported_deg)
                time.sleep(cfg.settle_s)
                cam.flush()
                frame = cam.grab()
                self.storage.save_frame(scan_id, i, frame.image, FrameMeta(
                    angle_idx=i, commanded_deg=pose.commanded_deg,
                    reported_deg=pose.reported_deg, timestamp=frame.timestamp))
                if on_progress:
                    on_progress(i + 1, cfg.frames)
            self.storage.finalize_scan(scan_id, expected_frames=cfg.frames)
            return scan_id
        except BaseException as exc:  # incl. KeyboardInterrupt: mark the scan failed, then re-raise
            if scan_id is not None:
                try:
                    self.storage.fail_scan(scan_id, f"{type(exc).__name__}: {exc}")
                except Exception:
                    log.exception("fail_scan failed for %s", scan_id)
            raise
        finally:
            self._cleanup(connected)

    def _cleanup(self, connected: bool) -> None:
        """Best-effort home (only if the turntable connected), then close both devices.

        Never masks the original error."""
        steps = [("home", self.turntable.home)] if connected else []
        steps += [("turntable.close", self.turntable.close), ("camera.close", self.camera.close)]
        for name, fn in steps:
            try:
                fn()
            except Exception:
                log.exception("cleanup step %s failed", name)
