# Stage 1 Tasks (v0.1, 2026-12-04) cap $150. Source: INTAKE.md A1-A4, ROSTER.md
Budget: PM 15 | Backend 95 | Reviewer 15 | Fiscal 3 | Reserve 22 (BLE overrun only, PM releases).
Gates: fiscal check after T2/T3-T5 done and at end (T8). UNKNOWN/HOLD -> escalate user.

| ID | Task | Owner | Deps | Owned files | Budget | Status |
|---|---|---|---|---|---|---|
| T1 | Contracts + schema + repo skeleton (pyproject, src/ai_inspect/{turntable,camera,storage,orchestrator,gui}/ empty pkgs, tests/) | PM/architect | none | docs/contracts.md, pyproject.toml, src/ai_inspect/**/__init__.py | $15 (PM total) | DONE |
| T2 | BLE spike (CRITICAL PATH): discover Revopoint turntable, find write characteristic, rotate to angle, step-and-settle; document protocol; implement RevopointTurntable | Backend | T1 | src/ai_inspect/turntable/revopoint.py, docs/ble_protocol.md, scripts/ble_spike.py | $30 (+reserve) | DONE (merged 586dcee; 15 tests pass on main; 15 deg step 1.35 s mean, n=69, per docs/ble_protocol.md; reserve use UNKNOWN) |
| T3 | Turntable interface + MockTurntable + ScanOrchestrator (rotate->settle->flush->grab x24, pose cmd vs reported log) | Backend | T1 | src/ai_inspect/turntable/{base,mock}.py, src/ai_inspect/orchestrator/**, tests/test_orchestrator.py | $25 | DONE (e083293) |
| T4 | Camera interface + MockCamera + OpenCVCamera (webcam, buffer flush) | Backend | T1 | src/ai_inspect/camera/**, tests/test_camera.py | $10 | DONE (e083293) |
| T5 | Storage: SQLite schema v1, per-scan folder, JSON sidecar, save_frame | Backend | T1 | src/ai_inspect/storage/**, tests/test_storage.py | $10 | DONE (e083293) |
| T6 | Minimal GUI: one Scan button + progress, calls orchestrator only (PySide6 if Thor wheels OK, else tkinter; record R3 result) | Backend | T3,T4,T5 | src/ai_inspect/gui/**, src/ai_inspect/__main__.py | $15 | DONE (merged; tkinter, R3 noted; storage check_same_thread change approved by user; 17 tests pass on main) |
| T7 | Integration: wire RevopointTurntable, config select mock/real, README, one manual HW run + timing | Backend | T2,T6 | README.md, src/ai_inspect/config.py | $5 | DONE (merged; 17 tests pass on main; A1 54.6/54.4/57.0 s, A2 0.10 deg, A4 offline OK; __main__ still hardcodes mocks, see below) |
| T8 | Reviewer diff (+tech-debt register) then fiscal check, Stage 1 demo | Reviewer, Fiscal | T7 | .agents/review/** (none else) | $15 / $3 | PENDING |

Parallel: T2 || (T3,T4,T5). T3-T5 have disjoint files; may share one session. Non-code files outside owned lists: PM only.
No author/reviewer overlap: Reviewer must not write src. Security, SOP, QA, UX deferred.

## Acceptance (traceability)
| Req | Criterion | Tasks | Evidence (fill on completion) |
|---|---|---|---|
| A1 | One click -> 24 frames ~15 deg, metadata saved, <180 s for 72 frames (tilts -30/0/+30 x 24), per user 2026-12-04 (was <60 s for 24; mock test now; Thor HW run once) | T3,T5,T6,T7 | mock test test_24_frames_at_15_deg passes (tests/test_orchestrator.py); 15 tests pass total on main e083293 (11 orchestrator+camera, 4 storage); Thor HW (real Revopoint + webcam, 2026-12-04, `python -m ai_inspect.config scan`): 24 frames in 54.6 s, 54.4 s (offline), 57.0 s via GUI ScanController thread; all <60 s but margin is 3-6 s (per frame ~1.9 s: 1.35 step + 0.5 settle; includes connect + final home) |
| A2 | Re-run gives same angle idx/poses; commanded vs reported pose logged | T3,T5 | mock test test_repeatable_poses_and_logging passes (tests/test_orchestrator.py); HW: 2 real runs, reported-vs-commanded max err 0.10 deg, run1 vs run2 reported max diff 0.10 deg; camera check: platter-marker shift between same-index frames of run1/run2 mean 0.06 px, max 0.22 px (<0.1 deg at platter edge), all 24 idx, 640x480 |
| A3 | New camera = new adapter only; orchestrator unchanged | T3,T4 | test_camera_swap_needs_no_orchestrator_change passes (found in tests/test_orchestrator.py, not test_camera.py; verified by reading); OpenCVCamera unit-tested only, no HW |
| A4 | Runs with no network | T6,T7 | HW scan run inside `unshare -Un` (no network interfaces; curl github.com failed): 24 frames OK, 54.4 s. tkinter (Tk 8.6) opens on Thor :1; R3 tkinter result: works |
Change control: scope/target changes go to PM; material ones to user.

## Blockers / risks
- R1 BLE protocol undocumented: T2 may overrun; fallback = sniffing/Revopoint SDK; mock keeps T3-T6 moving.
- Needs a physical turntable + Windows/Jetson BLE access for T2 (user must make hardware available).
- .agents/INDEX.md does not exist (not read). Zebra brand file status UNKNOWN (BRANDING_UNVERIFIED, non-blocking).
- R3 (GUI toolkit, T6 result): PySide6 6.12.1 on PyPI ships wheels for win_amd64 and manylinux_2_39_aarch64 (needs glibc >= 2.39), but install/run on Jetson Thor was NOT confirmed (no hardware access). Decision: tkinter (stdlib, no new dependency). Revisit PySide6 only after a Thor `pip install PySide6` + window test; GUI logic is isolated in ScanController so a toolkit swap touches only `run_gui`. Thor needs the `python3-tk` apt package if absent.
- Fiscal telemetry: no usage data yet -> treat as UNKNOWN, not zero.

- Status 2026-12-04: T3-T5 gate reached; fiscal usage UNKNOWN until figures supplied.
- pytest needs PYTHONPATH=src (package not pip-installed in .venv) or run pip install -e .
- Lesson: A1/A2 shared one checkout and clobbered branches; use separate git worktrees (AI_Inspect_orch, AI_Inspect_A2).

## Standing task S1 (all sessions, all tasks, until Stage 1 ends)
- Check in at task start and after each commit/milestone (no polling loops): git fetch, re-read TASKS.md and .agents/inbox/*.md, obey PM instructions.
- Log /cost (or UNKNOWN, never estimate) to .agents/usage/<branch>.log at each check-in; push every 15 min and at milestones.
- PM feeds the latest log lines to the fiscal controller at milestones (after T2, T3-T5, T8).
- Cost note: timed polling loops were tried and dropped (not working, token cost).
- Status 2026-12-04: T2 merged. Arithmetic only, not a measurement: 24 x (1.35 s step + 0.5 s settle) ~ 44 s, under the 60 s A1 target; real timed run is T7. T6 merged after user approved the storage/base.py check_same_thread=False edit.
- Status 2026-12-04: T7 merged. Open: __main__.py hardcodes mocks; 3-line change to use config.build_orchestrator approved by PM, assigned to T6 owner (A2). A1 margin only 3-6 s under 60 s. Jetson PAT in ~/.git-credentials: user to revoke at end.
- Status 2026-12-04: feat/main-config merged (18 tests pass on main). T8 reviewer started (GO).
- Decisions 2026-12-04 (user): contracts v0.2 approved (fail_scan/failed status, Camera.camera_id, always-home). DEFERRED to Stage 2: operator input for device/stage/cycle (reviewer M, GUI hardcodes baseline/cycle 0), A1 margin/settle_s tuning (3-6 s margin accepted).
- Status 2026-12-04: fix round F merged (storage hardening, fail_scan, camera_id, always-home, +revopoint/orchestrator tests); 78 tests pass on main. Jetson HW re-run after these code changes not yet done (A1/A2/A4 numbers pre-date them).
- 2026-12-04 user request: sweep the turntable tilt axis as well as rotation. New scope vs Stage 1 intake. T9 (Jetson tilt spike) queued; contracts v0.3 + orchestrator/storage changes pending user answers on tilt levels, frame count, time target.
- Decision 2026-12-04 (user): tilt sweep -30/0/+30, 72 frames, A1 target raised to 180 s; user accepted tilt safety risk. Contracts v0.3 issued. Tasks T9 (spike), T-A2, T-A1, J-sweep in COORDINATION.md. Previous HW numbers (24 frames 54-57 s) are single-ring baseline.
- 2026-12-04 (user): CV60 is the USB series. Research docs docs/research/cv60-multicam.md and vision-and-3d.md merged as DRAFTS; Stage 2/3 + CV60 spike + multi-camera work ON HOLD (no dispatch, no verification pass) until the user lifts it.

