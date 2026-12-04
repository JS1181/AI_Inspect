# AI_Inspect Contracts v0.2 (Stage 1; v0.2 changes user-approved 2026-12-04)
Python 3.11+, sync API, numpy BGR uint8 images. Drivers sit behind these interfaces; mocks required for each.

## Turntable (turntable/base.py)
- `connect() -> None`, `close() -> None`
- `home() -> None`: move to 0 deg reference.
- `rotate_to(deg: float) -> PoseResult`: absolute, blocking until motion complete; `deg` in [0,360).
- `PoseResult{commanded_deg: float, reported_deg: float | None}`. reported None if hardware gives no feedback.
- Errors: `TurntableError` (connection lost, timeout). Settle delay is orchestrator's job, not driver's.
- Impls: MockTurntable (instant, optional jitter), RevopointTurntable (bleak).

## Camera (camera/base.py)
- `open() -> None`, `close() -> None`
- `flush() -> None`: discard buffered frames.
- `camera_id: str` (abstract property, required of every adapter; orchestrator reads it for create_scan).
- `grab() -> Frame`; `Frame{image: ndarray, timestamp: float, camera_id: str}`.
- Errors: `CameraError`.
- Impls: MockCamera (synthetic frames), OpenCVCamera. CV60 = new adapter only (A3).

## Storage (storage/base.py)
- `create_scan(device_id, session_id, stage, cycle, camera_id) -> scan_id`
- `save_frame(scan_id, idx: int, img: ndarray, meta: FrameMeta) -> path`; `FrameMeta{angle_idx, commanded_deg, reported_deg, timestamp}`
- `finalize_scan(scan_id) -> None`: writes JSON sidecar, marks complete.
- `fail_scan(scan_id, reason: str) -> None`: marks status='failed', stores reason, writes sidecar with the frames saved so far. Orchestrator calls it on any error/abort mid-scan. Status values: in_progress, complete, failed.
- Layout: `<root>/<device_id>/<session_id>/<scan_id>/frame_<idx:02d>.png` + `scan.json`.
- IDs: stable strings, e.g. `scan_<UTC yyyymmddThhmmss>_<4 hex>`.

## ScanOrchestrator (orchestrator/)
`ScanOrchestrator(turntable, camera, storage, cfg).run(device_id, session_id, stage, cycle, on_progress=None) -> scan_id`
Loop for i in 0..23: `rotate_to(i*15)` -> sleep `settle_s` -> `camera.flush()` -> `grab()` -> `save_frame`. Always home and close (success or error); on error also `storage.fail_scan`. GUI calls only this.
cfg: frames=24, settle_s (default 0.5), root path.

## Schema v1 (SQLite `ai_inspect.db`, schema_version table)
- device(device_id PK, name, created_at)
- test_session(session_id PK, device_id FK, label, started_at)
- scan(scan_id PK, session_id FK, stage, cycle, timestamp, camera_id, turntable_pose_json, status, schema_version)
- frame(scan_id FK, angle_idx, path, commanded_deg, reported_deg, timestamp; PK(scan_id, angle_idx))
Sidecar `scan.json` mirrors scan + frame rows + schema_version, so server sync = copy. Stage 2 adds defect tables (persistent defect_id per device) via migration.
