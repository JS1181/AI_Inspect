# Stage 1 Tasks (v0.1, 2026-12-04) cap $150. Source: INTAKE.md A1-A4, ROSTER.md
Budget: PM 15 | Backend 95 | Reviewer 15 | Fiscal 3 | Reserve 22 (BLE overrun only, PM releases).
Gates: fiscal check after T2/T3-T5 done and at end (T8). UNKNOWN/HOLD -> escalate user.

| ID | Task | Owner | Deps | Owned files | Budget |
|---|---|---|---|---|---|
| T1 | Contracts + schema + repo skeleton (pyproject, src/ai_inspect/{turntable,camera,storage,orchestrator,gui}/ empty pkgs, tests/) | PM/architect | none | docs/contracts.md, pyproject.toml, src/ai_inspect/**/__init__.py | $15 (PM total) |
| T2 | BLE spike (CRITICAL PATH): discover Revopoint turntable, find write characteristic, rotate to angle, step-and-settle; document protocol; implement RevopointTurntable | Backend | T1 | src/ai_inspect/turntable/revopoint.py, docs/ble_protocol.md, scripts/ble_spike.py | $30 (+reserve) |
| T3 | Turntable interface + MockTurntable + ScanOrchestrator (rotate->settle->flush->grab x24, pose cmd vs reported log) | Backend | T1 | src/ai_inspect/turntable/{base,mock}.py, src/ai_inspect/orchestrator/**, tests/test_orchestrator.py | $25 |
| T4 | Camera interface + MockCamera + OpenCVCamera (webcam, buffer flush) | Backend | T1 | src/ai_inspect/camera/**, tests/test_camera.py | $10 |
| T5 | Storage: SQLite schema v1, per-scan folder, JSON sidecar, save_frame | Backend | T1 | src/ai_inspect/storage/**, tests/test_storage.py | $10 |
| T6 | Minimal GUI: one Scan button + progress, calls orchestrator only (PySide6 if Thor wheels OK, else tkinter; record R3 result) | Backend | T3,T4,T5 | src/ai_inspect/gui/**, src/ai_inspect/__main__.py | $15 |
| T7 | Integration: wire RevopointTurntable, config select mock/real, README, one manual HW run + timing | Backend | T2,T6 | README.md, src/ai_inspect/config.py | $5 |
| T8 | Reviewer diff (+tech-debt register) then fiscal check, Stage 1 demo | Reviewer, Fiscal | T7 | .agents/review/** (none else) | $15 / $3 |

Parallel: T2 || (T3,T4,T5). T3-T5 have disjoint files; may share one session. Non-code files outside owned lists: PM only.
No author/reviewer overlap: Reviewer must not write src. Security, SOP, QA, UX deferred.

## Acceptance (traceability)
| Req | Criterion | Tasks | Evidence (fill on completion) |
|---|---|---|---|
| A1 | One click -> 24 frames ~15 deg, metadata saved, <60 s (mock test now; Thor HW run once) | T3,T5,T6,T7 | tests + timing log: TBD |
| A2 | Re-run gives same angle idx/poses; commanded vs reported pose logged | T3,T5 | test: TBD |
| A3 | New camera = new adapter only; orchestrator unchanged | T3,T4 | MockCamera vs OpenCVCamera swap test: TBD |
| A4 | Runs with no network | T6,T7 | run with network disabled: TBD |
Change control: scope/target changes go to PM; material ones to user.

## Blockers / risks
- R1 BLE protocol undocumented: T2 may overrun; fallback = sniffing/Revopoint SDK; mock keeps T3-T6 moving.
- Needs a physical turntable + Windows/Jetson BLE access for T2 (user must make hardware available).
- .agents/INDEX.md does not exist (not read). Zebra brand file status UNKNOWN (BRANDING_UNVERIFIED, non-blocking).
- R3 (GUI toolkit, T6 result): PySide6 6.12.1 on PyPI ships wheels for win_amd64 and manylinux_2_39_aarch64 (needs glibc >= 2.39), but install/run on Jetson Thor was NOT confirmed (no hardware access). Decision: tkinter (stdlib, no new dependency). Revisit PySide6 only after a Thor `pip install PySide6` + window test; GUI logic is isolated in ScanController so a toolkit swap touches only `run_gui`. Thor needs the `python3-tk` apt package if absent.
- Fiscal telemetry: no usage data yet -> treat as UNKNOWN, not zero.
