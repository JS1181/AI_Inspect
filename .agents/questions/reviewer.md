# reviewer -> PM: T8 findings (main @ 32913b2, 2026-12-04). Read-only review; tests not run. /cost: UNKNOWN.
Severity: H = fix before relying on results, M = fix soon, L = nit/debt.

## Correctness
- H storage/base.py:98-114 finalize_scan marks status='complete' for any frame count (0..23 accepted); never checks the expected count. Any caller other than the happy-path orchestrator yields a "complete" partial scan.
- H orchestrator/scan.py:30-52 + storage: a failed/aborted scan stays status='in_progress' forever with partial frames and no scan.json; no 'failed' status, no abort hook. Stage 2 cannot tell crashed from running. Needs storage fail/abort call (contract change -> PM).
- M storage/base.py:107-110 finalize_scan on unknown scan_id: dict(None) -> TypeError, whereas save_frame raises KeyError (storage/base.py:121). Inconsistent, untested.
- M storage/base.py:92 INSERT OR REPLACE silently overwrites a frame row and PNG on repeated idx; masks bugs. Use plain INSERT.
- M storage/base.py:113 scan.json written non-atomically (write_text); a crash leaves a truncated sidecar. Write temp + os.replace.
- M gui/app.py:177,181-187 closing the window mid-scan kills the daemon worker: no home/close, scan stays in_progress, BLE link may stay held ("other client connected" on next connect). No cancel button; settle sleep (scan.py:37) is not interruptible.
- M gui/app.py:163-166, __main__.py:135-136 stage fixed "baseline", cycle 0, device_001/session_001 for every click. A re-scan after a drop test is stored as baseline cycle 0, so baseline-vs-current (the done criterion) is unusable. No operator input for device/stage/cycle.
- M orchestrator/scan.py:35-42 one failed rotate/grab aborts a ~55 s scan with no retry; partial data kept.
- M orchestrator/scan.py:47-52 after a TurntableError (connection lost) cleanup home() can block up to move_timeout_s+10 = 70 s (revopoint.py:243); the GUI shows no error while that runs.
- L turntable/revopoint.py:127-128,203-205 after a remote disconnect _client=None but _loop stays; a second connect() without close() starts a new loop/thread and leaks the old. Orchestrator always closes, so only direct users hit it.
- L turntable/revopoint.py:239-240 moves <= 0.5 deg are skipped, up to 0.5 deg error reported without a move. Fine at 15 deg steps; matters for Stage 2 alignment (R2).
- L __main__.py / gui path: no logging.basicConfig (only config.py:104 sets it), so the A2 commanded-vs-reported INFO log (scan.py:36) is dropped via `python -m ai_inspect`. Values are still persisted in frame table and sidecar.

## Contract deviations
- M storage/base.py:50 Storage is a concrete class, not an interface; contract says base.py is the interface with mocks for each. Orchestrator tests use an ad-hoc FakeStorage (tests/test_orchestrator.py:10).
- M camera/base.py:268 Camera.camera_id is a bare annotation and absent from the contract; orchestrator reads cam.camera_id (scan.py:33) instead of Frame.camera_id. A CV60 adapter that omits it fails with AttributeError at scan start (A3 gap). Make it an abstract property and add to contracts.md.
- L orchestrator/scan.py:18 ScanConfig.root unused; root duplicated in AppConfig and Storage (config.py:86-87).
- L Contract says "home/close on error"; code homes on success too (extra ~1.4 s inside A1 timing). Amend contract wording to "always".
- L storage/base.py:111 sidecar exposes parsed "turntable_pose" instead of scan.turntable_pose_json, so sidecar is not a 1:1 row mirror.

## A1-A4
- A1 margin thin: 54.4-57.0 s vs 60 s (jetson.md J5). The timed run includes BLE discovery/connect (scan_timeout_s up to 10 s, revopoint.py:50) on every click plus the final home. One rediscovery or slower speed breaks it. Timing is manual only.
- A2: mock test (test_orchestrator.py:60) compares commanded values, trivially identical. reported_deg is a firmware step counter, not an encoder, so it cannot detect slip; the physical marker check (0.22 px max) is the only real evidence.
- A3: swap test (test_orchestrator.py:101) subclasses MockCamera, so it proves little; no test with a minimal non-Mock Camera.
- A4: manual only (unshare -Un). No code path needs network. OK.

## Windows / aarch64 portability
- M pyproject.toml:8-12 deps unpinned (Jetson got opencv-python 5.1.0, bleak 3.1.0). tkinter needs apt python3-tk on Jetson, undeclared. pytest needs PYTHONPATH=src (laptop-a2.md); no `pythonpath=["src"]` in pytest config.
- L camera/opencv.py:302-311 default backend (MSMF on Windows) is slow to open and ignores BUFFERSIZE; cap.set width/height results unchecked (720p+ drops to 5 fps, which would break A1). No env knob for flush_reads.
- L revopoint.py:105-110 BLE address semantics differ per OS (MAC on Windows/Linux); address fallback is BlueZ-specific.
- L storage/base.py:122 device_id/session_id used unsanitized as directory names: ':' '/' etc. fail on Windows or traverse. (Security deferred; Windows correctness is real.)

## Missing tests for risky code
- H turntable/revopoint.py (246 lines): zero tests. _wrap180, wrap 345->0, _amove stable/timeout/STOP branches, shortest-path and tolerance skip, notify vs read fallback. All testable with a fake client; this is the critical-path driver.
- M orchestrator: no test for connect() failure (cleanup on unconnected device), create_scan failure, rotate_to TurntableError mid-scan, camera.open failure leaving turntable connected, cleanup order (home -> turntable.close -> camera.close).
- M storage integrity: no test for finalize with missing frames, duplicate idx, finalize unknown scan, status transitions, non-ASCII root path, reopen with different schema_version (no version check at storage/base.py:57-58; a v2 DB opens silently).
- L gui: run_gui (tk) untested; only ScanController.

## Unneeded complexity
- L config.py:90-114 duplicates __main__.py (second CLI with --gui plus headless scan).
- L revopoint.py:39-53 twelve tunables, two arrival tolerances, notify+read dual path (121-126, 137-157); the untested dual path is the cost.
- L storage/base.py:116-122 _scan_dir queries the DB per frame (trivial; cache the dir).

# R3 / RC1 re-check (main @ b0ab746, 2026-12-04). pytest run by reviewer: 78 passed. /cost: UNKNOWN.

## FIXED (verified in code + tests)
- storage/base.py:128-136 finalize_scan(expected_frames) fails the scan and raises ValueError on count mismatch; test_storage.py:67.
- storage/base.py:138-141,153-161 fail_scan + status 'failed' + sidecar with partial frames and failure_reason; orchestrator/scan.py:50-56 calls it on BaseException (incl. KeyboardInterrupt); tests test_orchestrator.py:249-299, test_storage.py:116.
- finalize/fail on unknown scan -> KeyError (storage/base.py:143-146); test_storage.py:78,126.
- Duplicate frame no longer overwrites: plain INSERT, row before file, IntegrityError (storage/base.py:105-119); test_storage.py:83.
- Atomic sidecar via tmp + os.replace (storage/base.py:159-161); test_storage.py:92.
- Schema version checked on open (storage/base.py:72-78); test_storage.py:106.
- IDs validated incl. Windows reserved names (storage/base.py:40-50,86-87); test_storage.py:99.
- camera_id abstract property (camera/base.py:22-25) + contracts v0.2; test_orchestrator.py:226,235 uses a non-Mock MinimalCamera.
- Always-home contract wording fixed; home skipped when turntable never connected (scan.py:30-36,59-66); tests :131,146,180,191.
- Revopoint tests: 21 tests (tests/test_revopoint.py) cover _wrap180, wrap 345->0, stable/stop/timeout/STOP branches, shortest path, tolerance skip, notify/read fallback, chunking. Closes the H gap for _amove/rotate_to/_aquery.

## STILL OPEN
- M gui/app.py:177-187 window close mid-scan kills worker thread, no home/close/fail_scan (daemon), BLE may stay held; no cancel. Unchanged.
- M scan.py:63 post-failure home() can still block up to 70 s (revopoint.py:243) when the turntable connected then dropped. Unchanged.
- L revopoint.py:127-128,203-205 reconnect-without-close leaks loop/thread; connect()/close()/home()/_aconnect still untested (tests use FakeClient on _amove/rotate_to/_aquery only).
- L storage/base.py:86-87 ids are validated in create_scan, i.e. after BLE connect + camera open + (on error) home; a bad id costs a full connect cycle. Validate at orchestrator start / GUI.
- L Storage still concrete (no ABC/mock); ScanConfig.root unused (scan.py:18); two CLIs; no logging setup on GUI launch; unpinned deps / PYTHONPATH=src; OpenCV backend/res/flush_reads issues. All unchanged (DEBT D9, D11, D12, D8).
- L A1 timing / A2 evidence still manual (accepted by user for A1 margin).
- DEFERRED by user: stage/cycle/device hard-coded in GUI.

## NEW (low; no regressions found)
- L storage/base.py:128-136 + scan.py:50-56 count mismatch calls fail_scan twice (finalize then orchestrator); benign, final reason is the ValueError text.
- L storage/base.py:138-141 fail_scan has no status guard: can flip a 'complete' scan to 'failed' if called by another caller.
- L storage/base.py:43-44,50 id check is case-sensitive but Windows dirs are not: "Dev" and "dev" map to one folder.
- L storage/base.py:85-95,105 failure reason exists only in scan.json, not in DB (schema v1 has no column); lost if the sidecar write fails. Frame file name uses idx but row uses meta.angle_idx; a mismatch is not rejected.
- L storage/base.py:117-118 write_bytes failing mid-write leaves a partial PNG (row rolls back, file remains).
No contract deviations remain between contracts v0.2 and code except Storage-as-ABC (D9).
