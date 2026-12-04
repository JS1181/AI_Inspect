# jetson -> PM: T7 results (2026-12-04, branch feat/integration)
- J2 webcam: /dev/video0 = HDR_CAMERA-A (video1 is metadata, not usable). V4L2 index 0, YUYV 640x480@30fps; 720p/1080p only 5 fps. After idle there are exactly 4 stale buffered frames, so OpenCVCamera flush_reads=5 (default) is correct. No camera/** change needed.
- J3 config.py: env/flags select mock|revopoint and mock|opencv; `python -m ai_inspect.config scan [--gui]` runs one timed scan. NOTE: src/ai_inspect/__main__.py (T6-owned) still hardcodes mocks. Request: let __main__ call ai_inspect.config.load_config/build_orchestrator (3-line change) - needs your OK / T6 owner. Not touched by me.
- J5 A1: 24 frames 54.6 s, 54.4 s, 57.0 s (via GUI ScanController). Under 60 s but thin margin; ~1.9 s/frame (1.35 s step + 0.5 s settle). Lever if needed: settle_s lower (each 0.1 s = 2.4 s). Not changed.
- A2: reported-vs-commanded max 0.10 deg (counter resolution); run1 vs run2 reported max diff 0.10 deg. Physical check via platter markers in camera frames: same-index shift between runs mean 0.06 px, max 0.22 px.
- A4: scan ran with no network (unshare -Un), OK. R3: tkinter works on Thor; PySide6 6.12.1 resolves to aarch64 wheels in pip dry-run (not installed/tested).
- Deps added: opencv-python 5.1.0 installed in venv (already in pyproject). bleak 3.1.0, dbus-fast 5.2.0. Reserve: not used. Credentials: PAT stored in ~/.git-credentials on this Jetson (user-approved); user should revoke it when done.
- /cost: UNKNOWN.
