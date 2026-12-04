from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ai_inspect.storage.base import FrameMeta

log = logging.getLogger(__name__)


@dataclass
class ScanConfig:
    frames: int = 24  # per ring
    settle_s: float = 0.5
    root: Path = Path("data")
    tilts: tuple[float, ...] = (0.0,)  # production sweep: (-30.0, 0.0, 30.0)

    @property
    def total_frames(self) -> int:
        return len(self.tilts) * self.frames


class ScanOrchestrator:
    def __init__(self, turntable, camera, storage, cfg: ScanConfig | None = None):
        self.turntable, self.camera, self.storage = turntable, camera, storage
        self.cfg = cfg or ScanConfig()

    def run(self, device_id: str, session_id: str, stage: str, cycle: int,
            on_progress: Callable[[int, int], None] | None = None) -> str:
        tt, cam, cfg = self.turntable, self.camera, self.cfg
        step = 360.0 / cfg.frames
        total = cfg.total_frames
        scan_id: str | None = None
        connected = False
        try:
            tt.connect()
            connected = True
            cam.open()
            scan_id = self.storage.create_scan(device_id, session_id, stage, cycle, cam.camera_id)
            for t_idx, tilt in enumerate(cfg.tilts):
                tilt_pose = tt.tilt_to(tilt)
                log.info("tilt %d commanded=%.2f reported=%s", t_idx, tilt_pose.commanded_deg,
                         tilt_pose.reported_deg)
                time.sleep(cfg.settle_s)
                for i in range(cfg.frames):
                    pose = tt.rotate_to(i * step)
                    log.info("tilt %d frame %d commanded=%.2f reported=%s", t_idx, i,
                             pose.commanded_deg, pose.reported_deg)
                    time.sleep(cfg.settle_s)
                    cam.flush()
                    frame = cam.grab()
                    seq = t_idx * cfg.frames + i  # flat sequence number, unique per scan
                    self.storage.save_frame(scan_id, seq, frame.image, FrameMeta(
                        angle_idx=i, commanded_deg=pose.commanded_deg,
                        reported_deg=pose.reported_deg, timestamp=frame.timestamp,
                        tilt_idx=t_idx, commanded_tilt_deg=tilt_pose.commanded_deg,
                        reported_tilt_deg=tilt_pose.reported_deg))
                    if on_progress:
                        on_progress(seq + 1, total)
            self.storage.finalize_scan(scan_id, expected_frames=total)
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
        """Best-effort tilt_home, home (only if the turntable connected), then close both devices.

        Each step is independent; never masks the original error."""
        steps = [("tilt_home", self.turntable.tilt_home), ("home", self.turntable.home)] if connected else []
        steps += [("turntable.close", self.turntable.close), ("camera.close", self.camera.close)]
        for name, fn in steps:
            try:
                fn()
            except Exception:
                log.exception("cleanup step %s failed", name)
