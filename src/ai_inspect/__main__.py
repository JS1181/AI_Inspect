"""Entry point: python -m ai_inspect [--root DIR] [--device ID] [--session ID].

Uses mock turntable/camera until config-based hardware selection lands (T7).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ai_inspect.camera import MockCamera
from ai_inspect.gui import run_gui
from ai_inspect.orchestrator import ScanConfig, ScanOrchestrator
from ai_inspect.storage import Storage
from ai_inspect.turntable import MockTurntable


def main() -> None:
    p = argparse.ArgumentParser(prog="ai_inspect")
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--device", default="device_001")
    p.add_argument("--session", default="session_001")
    a = p.parse_args()
    cfg = ScanConfig(root=a.root)
    orch = ScanOrchestrator(MockTurntable(), MockCamera(), Storage(a.root), cfg)
    run_gui(orch, a.device, a.session)


if __name__ == "__main__":
    main()
