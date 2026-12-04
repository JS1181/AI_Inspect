"""Entry point: python -m ai_inspect [--root DIR] [--device ID] [--session ID].

Mock vs real devices are selected by AI_INSPECT_* env vars (see ai_inspect.config).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ai_inspect.config import build_orchestrator, load_config
from ai_inspect.gui import run_gui


def main() -> None:
    p = argparse.ArgumentParser(prog="ai_inspect")
    p.add_argument("--root", type=Path)
    p.add_argument("--device", default="device_001")
    p.add_argument("--session", default="session_001")
    a = p.parse_args()
    cfg = load_config()
    cfg.root = a.root or cfg.root
    run_gui(build_orchestrator(cfg), a.device, a.session)


if __name__ == "__main__":
    main()
