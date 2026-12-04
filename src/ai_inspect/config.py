"""Device selection (mock vs real) and app wiring.

Environment variables (all optional; defaults give a fully mocked app):
  AI_INSPECT_TURNTABLE   mock | revopoint            (default mock)
  AI_INSPECT_CAMERA      mock | opencv               (default mock)
  AI_INSPECT_BLE_ADDRESS turntable BLE address       (default: find by name)
  AI_INSPECT_BLE_SPEED   +CT,TURNSPEED value         (default: device default)
  AI_INSPECT_CAMERA_INDEX V4L2/OpenCV index          (default 0)
  AI_INSPECT_CAMERA_WIDTH / _HEIGHT                  (default 640 x 480)
  AI_INSPECT_SETTLE_S    settle delay after a move   (default 0.5)
  AI_INSPECT_TILTS       comma-separated tilt levels (default 0 = one ring, for mock tests)
                         production sweep: AI_INSPECT_TILTS=-30,0,30 (72 frames)
  AI_INSPECT_ROOT        data root                   (default ./data)

Headless run (no GUI), prints timing and poses:
  python -m ai_inspect.config scan [--turntable revopoint --camera opencv] [--gui]
"""
from __future__ import annotations

import argparse
import logging
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ai_inspect.camera import Camera, MockCamera, OpenCVCamera
from ai_inspect.orchestrator import ScanConfig, ScanOrchestrator
from ai_inspect.storage import Storage
from ai_inspect.turntable import MockTurntable, Turntable


@dataclass
class AppConfig:
    turntable: str = "mock"
    camera: str = "mock"
    ble_address: str | None = None
    ble_speed: float | None = None
    camera_index: int = 0
    camera_width: int = 640
    camera_height: int = 480
    settle_s: float = 0.5
    frames: int = 24  # per ring
    tilts: tuple[float, ...] = (0.0,)
    root: Path = Path("data")


def _opt(env: Mapping[str, str], key: str, cast, default):
    raw = env.get(key)
    return default if raw in (None, "") else cast(raw)


def _tilts(raw: str) -> tuple[float, ...]:
    tilts = tuple(float(x) for x in raw.split(",") if x.strip())
    if not tilts or any(not -30.0 <= t <= 30.0 for t in tilts):
        raise ValueError(f"AI_INSPECT_TILTS must be levels within [-30, 30], got {raw!r}")
    return tilts


def load_config(env: Mapping[str, str] | None = None) -> AppConfig:
    env = os.environ if env is None else env
    d = AppConfig()
    return AppConfig(
        turntable=_opt(env, "AI_INSPECT_TURNTABLE", str, d.turntable).lower(),
        camera=_opt(env, "AI_INSPECT_CAMERA", str, d.camera).lower(),
        ble_address=_opt(env, "AI_INSPECT_BLE_ADDRESS", str, d.ble_address),
        ble_speed=_opt(env, "AI_INSPECT_BLE_SPEED", float, d.ble_speed),
        camera_index=_opt(env, "AI_INSPECT_CAMERA_INDEX", int, d.camera_index),
        camera_width=_opt(env, "AI_INSPECT_CAMERA_WIDTH", int, d.camera_width),
        camera_height=_opt(env, "AI_INSPECT_CAMERA_HEIGHT", int, d.camera_height),
        settle_s=_opt(env, "AI_INSPECT_SETTLE_S", float, d.settle_s),
        tilts=_opt(env, "AI_INSPECT_TILTS", _tilts, d.tilts),
        root=_opt(env, "AI_INSPECT_ROOT", Path, d.root),
    )


def build_turntable(cfg: AppConfig) -> Turntable:
    if cfg.turntable == "mock":
        return MockTurntable()
    if cfg.turntable == "revopoint":
        from ai_inspect.turntable.revopoint import RevopointTurntable  # needs the "ble" extra

        return RevopointTurntable(address=cfg.ble_address, speed=cfg.ble_speed)
    raise ValueError(f"unknown turntable {cfg.turntable!r} (mock|revopoint)")


def build_camera(cfg: AppConfig) -> Camera:
    if cfg.camera == "mock":
        return MockCamera()
    if cfg.camera == "opencv":
        return OpenCVCamera(index=cfg.camera_index, width=cfg.camera_width, height=cfg.camera_height)
    raise ValueError(f"unknown camera {cfg.camera!r} (mock|opencv)")


def build_orchestrator(cfg: AppConfig) -> ScanOrchestrator:
    scan_cfg = ScanConfig(frames=cfg.frames, settle_s=cfg.settle_s, root=cfg.root, tilts=cfg.tilts)
    return ScanOrchestrator(build_turntable(cfg), build_camera(cfg), Storage(cfg.root), scan_cfg)


def _main() -> None:
    p = argparse.ArgumentParser(prog="python -m ai_inspect.config")
    p.add_argument("action", choices=["scan"])
    p.add_argument("--turntable", choices=["mock", "revopoint"])
    p.add_argument("--camera", choices=["mock", "opencv"])
    p.add_argument("--root", type=Path)
    p.add_argument("--device", default="device_001")
    p.add_argument("--session", default="session_001")
    p.add_argument("--gui", action="store_true", help="open the GUI instead of one headless scan")
    a = p.parse_args()
    cfg = load_config()
    cfg.turntable = a.turntable or cfg.turntable
    cfg.camera = a.camera or cfg.camera
    cfg.root = a.root or cfg.root
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    orch = build_orchestrator(cfg)
    if a.gui:
        from ai_inspect.gui import run_gui

        run_gui(orch, a.device, a.session)
        return
    t0 = time.monotonic()
    scan_id = orch.run(a.device, a.session, "baseline", 0)
    print(f"scan {scan_id}: {len(cfg.tilts) * cfg.frames} frames in {time.monotonic() - t0:.1f}s "
          f"(turntable={cfg.turntable}, camera={cfg.camera}, settle={cfg.settle_s}s)")


if __name__ == "__main__":
    _main()
