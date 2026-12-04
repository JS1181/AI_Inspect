# jetson -> PM: T7 results (2026-12-04, branch feat/integration)
- J2 webcam: /dev/video0 = HDR_CAMERA-A (video1 is metadata, not usable). V4L2 index 0, YUYV 640x480@30fps; 720p/1080p only 5 fps. After idle there are exactly 4 stale buffered frames, so OpenCVCamera flush_reads=5 (default) is correct. No camera/** change needed.
- J3 config.py: env/flags select mock|revopoint and mock|opencv; `python -m ai_inspect.config scan [--gui]` runs one timed scan. NOTE: src/ai_inspect/__main__.py (T6-owned) still hardcodes mocks. Request: let __main__ call ai_inspect.config.load_config/build_orchestrator (3-line change) - needs your OK / T6 owner. Not touched by me.
- J5 A1: 24 frames 54.6 s, 54.4 s, 57.0 s (via GUI ScanController). Under 60 s but thin margin; ~1.9 s/frame (1.35 s step + 0.5 s settle). Lever if needed: settle_s lower (each 0.1 s = 2.4 s). Not changed.
- A2: reported-vs-commanded max 0.10 deg (counter resolution); run1 vs run2 reported max diff 0.10 deg. Physical check via platter markers in camera frames: same-index shift between runs mean 0.06 px, max 0.22 px.
- A4: scan ran with no network (unshare -Un), OK. R3: tkinter works on Thor; PySide6 6.12.1 resolves to aarch64 wheels in pip dry-run (not installed/tested).
- Deps added: opencv-python 5.1.0 installed in venv (already in pyproject). bleak 3.1.0, dbus-fast 5.2.0. Reserve: not used. Credentials: PAT stored in ~/.git-credentials on this Jetson (user-approved); user should revoke it when done.
- /cost: UNKNOWN.

# jetson -> PM: T9 tilt spike results (2026-12-04, branch feat/tilt-spike) — K1-K4 done
- K1 verified: `+CR,TILTVALUE=<d>;` is ABSOLUTE; full range -30..+30 accepted in 5 deg steps (up, down, negative, back); every step within 0.1 deg of command; no firmware rejection, no stalls. `+QR,TILTVALUE;` works. Camera frames confirm physical tilt (+30 toward camera, -30 near edge-on).
- K2 timing: 15 deg move 2.6 s (n=12, 2.34-2.9), 30 deg return 4.6 s (up to 5.2), 5 deg step ~1.9 s. Slower than rotate. Settle = orchestrator job (settle_s) as usual. Tilt speed not tuned (default 6.8).
- Repeatability (3 cycles, reported-commanded): +-15 and +-30 spread <=0.1 deg; tilt 0 has ~0.5 deg reading hysteresis (0.2-0.3 from the - side, 0.3-0.5 from the + side), firmware deadband; TOZERO same. Camera shows <=0.2 px shift (crude).
- Independence: rotation at tilt +-30 behaves identically (1.35 s/15 deg, tilt unchanged). Tilt and rotate commands sent back to back run concurrently on the device; driver keeps them sequential.
- K3: added `RevopointTurntable.tilt_to(deg) -> PoseResult`, `tilt_home()`, `current_tilt()` (additive; rotate_to untouched; ValueError outside [-30,30]; skips command when already within 0.6 deg of target, since a 0.5 -> 0 command makes the firmware sit still). tilt_to is NOT in base.py yet (T-A1 owns that): driver methods will satisfy the abstract ones once added. Defaults: tilt_tol_deg 0.6, tilt_timeout_s 20.
- Sweep estimate for J-sweep: tilt transitions ~ -30 start (home 0 -> -30: 4.6 s), -30->0 4.6, 0->+30 4.6, back to 0 4.6 = ~18 s; three rings of 24 x (1.35 + 0.5 settle + grab) ~ 3 x 46 = ~138 s; total ~156-165 s vs 180 s target. TIGHT; levers: settle_s, tilt order (-30,0,30 then home costs a 30 deg return).
- RISK for the sweep: camera framing. At tilt +30 the platter fills the frame and leaves the top; at -30 it is nearly edge-on. Camera position/FOV (currently low and close, 640x480) likely needs adjusting before a 3-ring scan is useful. Not a contract issue.
- Tests: tilt_to has no unit tests (tests/** not mine). Existing 78 tests pass. Suggest laptop-a1 add fake-client tests (stopped-in-deadband, skip-when-within-tol, out-of-range ValueError, STOP on stall).
- /cost: UNKNOWN. Reserve unused.
