# AI_Inspect Intake (v0.1, 2026-12-04) — STATUS: APPROVED 2026-12-04 (scope, roster, $150 Stage 1 cap; 98% ID-continuity target accepted; security scope deferred past Stage 1)

## Scope brief
Offline lab subsystem: turntable multi-angle capture of devices under reliability test (drop/thermal/vibration), baseline-vs-current defect tracking over time.
Users: test/mechatronics engineers, lab technicians.
Done (POC end state): operator places device, clicks one button, gets side-by-side progression timeline of defect growth vs baseline.

## Stages
- Stage 1 (this week, cap $150): basic capture only — BLE turntable step-and-settle, webcam frame grab, 24 frames/360 deg, per-scan folder + metadata, minimal desktop GUI (one Scan button).
- Stage 2 (TBD, budget re-vault): alignment to baseline, image diffing + zero-shot SAM segmentation, defect IDs/tracking, mm2 growth, Stable/Growing/Critical, timeline view.
- Stage 3 (deferred): 3D reconstruction. Later: push to local server + continuous training; Power BI failure-tracking dashboard after first live release.
Out of scope: inline manufacturing detection, 3D mesh (until Stage 3), safety/e-stop (user: no concern now), SOPs (Stage 1 POC), Power BI.

## Constraints
- HW: Jetson AGX Thor T5000, latest JetPack; 100% offline lab network.
- Turntable: Revopoint dual-axis turntable (BLE). Protocol UNDOCUMENTED -> risk R1.
- Camera: undefined webcam now; Zebra CV60 in ~few weeks -> camera abstraction layer required.
- UI: desktop GUI (toolkit TBD by architect; propose PyQt/PySide if Thor wheels OK).
- Lighting: ambient/fixed Stage 1; hardware to be built out later.
- Dev on Windows/PyCharm, deploy to Jetson (Linux aarch64) -> keep hardware drivers behind interfaces with mock implementations.
- Branding: Zebra applies. Guideline file populated? UNKNOWN (verification dependency; does not block Stage 1).

## Dropped / changed
- "Zero motion blur" goal DROPPED by user. Settle delay + buffer flush kept as simple design, no sharpness gate.
- Retention/privacy: local only for now; user did not state sensitivity -> assume lab-internal.

## Data design (light, no server yet)
Local filesystem + SQLite. Hierarchy: device -> test_session -> scan(stage/cycle, timestamp, camera_id, turntable_pose) -> frame(angle_idx, path). Stable string IDs, schema_version, JSON sidecar per scan so later server sync/training export is a copy, not a migration. Defect tables added in Stage 2 (defect_id persistent per device).

## Architecture (simplest sufficient)
Single Python app, 3 interfaces: Turntable (BLE, bleak), Camera (OpenCV/V4L2 now, CV60 adapter later), Storage. ScanOrchestrator runs rotate->settle->flush->grab loop. GUI calls orchestrator only. Mock turntable/camera for Windows dev and tests.
Rejected: ROS / microservices (overbuilt for POC); cloud/server now (offline, deferred).

## Interface contracts (to be written by architect into docs/contracts.md)
Turntable.rotate_to(deg)/home(); Camera.grab()->frame; Storage.save_frame(scan_id, idx, img, meta).

## Acceptance criteria — Stage 1
A1 One click yields 24 frames at ~15 deg steps, saved with metadata, in <60 s on Thor (or mock + measured HW run once HW available).
A2 Re-run produces same angle indices/poses (repeatability logged as pose command vs reported).
A3 Camera swap requires only a new adapter, no orchestrator change.
A4 Runs with no network.
Stage 2 targets (proposed, need sign-off): same-angle alignment error <= X px/mm after registration; defect ID continuity >= 98% on a labelled validation set (replaces unprovable 100%).

## Risks
R1 Revopoint BLE protocol unknown (high, blocks real turntable control; mitigate: spike early, fall back to Revopoint SDK/sniffing, mock meanwhile).
R2 Turntable angular repeatability limits Stage 2 alignment (med).
R3 Thor/JetPack Python wheel availability for GUI/torch/SAM (med).
R4 mm2 needs scale reference/fiducial (Stage 2).
R5 CV60 interface unknown until delivered (low for Stage 1).
R6 $150 cap tight if BLE reverse-engineering drags (med).

## Assumptions
Budget $150 = AI usage cost for Stage 1. Security audit scope not given -> deferred, budgeted separately. Accessibility needs not given -> none now.

## Decisions preserved (human)
Drop motion-blur goal; no safety work; no SOP/PowerBI now; Stage 1 cap $150, re-vault at Stage 2; data structure designed now, server later.

## Open questions (non-blocking)
Zebra brand file populated? Security audit scope? Stage 2 date? Revopoint BLE doc/SDK availability?
