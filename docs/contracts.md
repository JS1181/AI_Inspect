# AI_Inspect Contracts v0.3 (Stage 1; v0.2 and v0.3 user-approved 2026-12-04; v0.3 = tilt sweep -30/0/+30, 72 frames)
Python 3.11+, sync API, numpy BGR uint8 images. Drivers sit behind these interfaces; mocks required for each.

## Turntable (turntable/base.py)
- `connect() -> None`, `close() -> None`
- `home() -> None`: move to 0 deg reference.
- `rotate_to(deg: float) -> PoseResult`: absolute, blocking until motion complete; `deg` in [0,360).
- `tilt_to(deg: float) -> PoseResult`: absolute tilt, blocking, `deg` in [-30,30]; reported_deg None if no feedback. `tilt_home()`: tilt to 0. Rotation and tilt are independent axes; settle is the orchestrator's job.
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
- `save_frame(scan_id, idx: int, img: ndarray, meta: FrameMeta) -> path`; `FrameMeta{angle_idx, commanded_deg, reported_deg, timestamp, tilt_idx=0, commanded_tilt_deg=0.0, reported_tilt_deg=None}`; `idx` is the flat sequence number 0..71 (tilt_idx*24 + angle_idx) and is unique per scan
- `finalize_scan(scan_id) -> None`: writes JSON sidecar, marks complete.
- `fail_scan(scan_id, reason: str) -> None`: marks status='failed', stores reason, writes sidecar with the frames saved so far. Orchestrator calls it on any error/abort mid-scan. Status values: in_progress, complete, failed.
- Layout: `<root>/<device_id>/<session_id>/<scan_id>/frame_<idx:02d>.png` (idx = flat sequence 0..71; angle_idx and tilt_idx in metadata)` + `scan.json`.
- IDs: stable strings, e.g. `scan_<UTC yyyymmddThhmmss>_<4 hex>`.

## ScanOrchestrator (orchestrator/)
`ScanOrchestrator(turntable, camera, storage, cfg).run(device_id, session_id, stage, cycle, on_progress=None) -> scan_id`
For each tilt level t in cfg.tilts (default (0.0,); production (-30, 0, 30)): `tilt_to(t)` -> sleep `settle_s`; then for i in 0..frames-1: `rotate_to(i*15)` -> sleep `settle_s` -> `camera.flush()` -> `grab()` -> `save_frame`. After the last ring: `tilt_home()` then `home()`. Expected frames = len(tilts)*frames (72 in production); passed to `finalize_scan`. Always home and close (success or error); on error also `storage.fail_scan`. GUI calls only this.
cfg: frames=24 per ring, tilts=(0.0,) default, settle_s (default 0.5), root path.

## Schema v2 (v1 + tilt; v1 DBs migrated, tilt_idx=0) (SQLite `ai_inspect.db`, schema_version table)
- device(device_id PK, name, created_at)
- test_session(session_id PK, device_id FK, label, started_at)
- scan(scan_id PK, session_id FK, stage, cycle, timestamp, camera_id, turntable_pose_json, status, schema_version)
- frame(scan_id FK, tilt_idx, angle_idx, path, commanded_deg, reported_deg, commanded_tilt_deg, reported_tilt_deg, timestamp; PK(scan_id, tilt_idx, angle_idx)); schema_version=2
Sidecar `scan.json` mirrors scan + frame rows + schema_version, so server sync = copy. Stage 2 adds defect tables (persistent defect_id per device) via migration.
