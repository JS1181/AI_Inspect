# laptop-a1 report: F-A1b (branch feat/orchestrator-contract-v02, from main 814dcd8)
Result: full suite 78 passed (3.5 s, PYTHONPATH=src). /cost: UNKNOWN. Edited only camera/**, orchestrator/**, tests/test_orchestrator.py (+ usage log, this report).

Changes
- camera/base.py: camera_id is an abstract property; MockCamera/OpenCVCamera expose it via _camera_id (constructor args unchanged).
- orchestrator/scan.py: finalize_scan(scan_id, expected_frames=cfg.frames); on any error (incl. KeyboardInterrupt) after create_scan, calls storage.fail_scan(scan_id, "<ExcType>: <msg>") then re-raises; fail_scan errors are logged, never mask the original. Cleanup always runs; home() is skipped if connect() never succeeded (obs. 1), closes still run in order home -> turntable.close -> camera.close.
- tests (+9): abstract camera_id; non-Mock Camera adapter (A3, 24 frames); finalize gets expected_frames, no fail_scan on success; fail_scan with reason on mid-scan error; fail_scan raising does not mask; KeyboardInterrupt; finalize mismatch -> fail + cleanup; camera.open failure -> no scan, no fail_scan; real Storage integration (complete sidecar with 4 frames; failed sidecar with failure_reason and 2 frames).
- Updated: connect-failure test now asserts no home; FakeStorage gained fail_scan/expected_frames.

Notes
- If finalize_scan(expected_frames) mismatches, real Storage already calls fail_scan and raises ValueError; the orchestrator then calls fail_scan again, so the sidecar reason becomes "ValueError: scan X: N frames saved, expected M" (same facts, prefixed). Harmless.
- Scans are marked failed only after create_scan; failures before it (connect, camera.open) create no scan row.
Waiting for next inbox instruction.
