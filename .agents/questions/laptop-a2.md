# laptop-a2 report (T6 follow-up, branch feat/main-config)
- src/ai_inspect/__main__.py now uses config.load_config + build_orchestrator (mock|real by AI_INSPECT_* env). --root overrides cfg.root; --device/--session kept. config.py untouched.
- Added tests/test_gui.py::test_main_builds_orchestrator_from_config (default env -> MockTurntable).
- pytest (PYTHONPATH=src): 18 passed.
- /cost: UNKNOWN. No questions.

# F-A2 report (branch feat/storage-hardening)
Edited only storage/base.py + tests/test_storage.py. pytest (PYTHONPATH=src): 34 passed (was 18; +6 test fns / 16 cases).
1. finalize_scan(scan_id, expected_frames=None): on mismatch marks status 'incomplete', still writes sidecar, then raises ValueError. Default None = old behaviour (contract holds). Orchestrator does not pass it yet (not my file); recommend PM have it call finalize_scan(scan_id, expected_frames=cfg.frames).
2. finalize_scan unknown scan_id -> KeyError (same as save_frame).
3. Plain INSERT in a transaction: duplicate idx raises sqlite3.IntegrityError and the existing PNG is untouched; PNG write failure rolls the row back.
4. scan.json written to scan.json.tmp then os.replace.
5. device_id/session_id: REJECTED with ValueError rather than silently rewritten (rewriting could make two ids collide on one dir). Allowed: 1-128 of [A-Za-z0-9._-], alnum first, no trailing '.', no Windows reserved names (con, nul, com1...). Existing callers' defaults (device_001, session_001) pass. Say if you prefer rewrite-to-underscore.
6. Open checks schema_version table: unexpected/multiple versions -> RuntimeError (connection closed).
/cost: UNKNOWN. No contract change.

# F-A2 item 7 (contracts v0.2): fail_scan
- Storage.fail_scan(scan_id, reason): status='failed', sidecar scan.json written atomically with frames saved so far + scan.failure_reason. Unknown scan_id -> KeyError.
- Status values now in_progress|complete|failed. Replaced my earlier 'incomplete' status: finalize_scan(expected_frames=N) mismatch now calls fail_scan(reason "n frames saved, expected N") then raises ValueError.
- Schema v1 has no reason column and the contract lists none, so reason is stored in the sidecar only (not in the DB). If PM wants it in SQLite, that needs a schema change: ask the user.
- pytest: 36 passed. /cost: UNKNOWN. Orchestrator wiring (fail_scan on error, expected_frames) is not mine.
