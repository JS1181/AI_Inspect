# Technical debt register (T8, 2026-12-04, main @ 32913b2). Owner: reviewer. Detail: .agents/questions/reviewer.md

| # | Item | Where | Type | Impact | Pay when |
|---|---|---|---|---|---|
| D1 | Zebra brand guideline file unverified; GUI neutral-styled | gui/app.py:1-5 (TODO) | Unknown | Branding non-compliance | Before external demo / Stage 2 UI |
| D2 | A1 margin only 3-6 s (54.4-57.0 s of 60); BLE rediscovery each click; settle 0.5 s + step 1.35 s | config.py, revopoint.py:50 | Shortcut | A1 can flip to fail | Any speed/camera change; lower settle_s (-2.4 s per 0.1) or reuse connection |
| D3 | GitHub PAT in ~/.git-credentials on Jetson | Jetson host | Ops | Credential exposure | Revoke at Stage 1 end |
| D4 | BLE reported_deg is a firmware step counter, not an encoder; no slip detection; 0 deg = power-on counter | revopoint.py:9, ble_protocol.md | Hardware limit (R2) | A2 evidence weak | Stage 2 (image registration) |
| D5 | RevopointTurntable has no tests | turntable/revopoint.py | Test gap | Critical-path regressions unseen | Before touching driver |
| D6 | Failed scans stay in_progress; finalize accepts partial scans; no cancel or close-window cleanup | scan.py, storage/base.py:98, gui/app.py | Shortcut | Ambiguous Stage 2 data | Before Stage 2 ingest |
| D7 | GUI hard-codes stage=baseline, cycle=0, device_001/session_001 | gui/app.py:163, __main__.py | Shortcut | Baseline-vs-current unusable | Before real test campaign |
| D8 | Camera abstraction gaps: camera_id not in contract, no resolution/exposure/intrinsics API, flush() = fixed 5 reads tuned to one webcam, resolution set unchecked | camera/base.py, opencv.py | Design gap (A3, R5) | CV60 adapter may force contract/orchestrator change | CV60 delivery |
| D9 | Storage concrete class, no interface/mock; contract text differs; ScanConfig.root unused | storage/base.py, scan.py:18 | Contract drift | Doc/impl mismatch | Next contract revision |
| D10 | Non-atomic sidecar write; INSERT OR REPLACE frames; no schema-version check on open; unsanitized ids in paths | storage/base.py | Shortcut | Integrity on crash / Windows | Before server sync |
| D11 | Two CLIs (config.py main vs __main__.py); no logging setup on GUI launch | config.py:90, __main__.py | Complexity | A2 pose log not emitted via GUI | Next cleanup |
| D12 | Unpinned deps; tkinter needs apt on Jetson; pytest needs PYTHONPATH=src; PySide6 aarch64 wheel only dry-run checked (R3) | pyproject.toml | Packaging | Non-reproducible installs | Release packaging |
| D13 | A1/A2/A3 evidence mock or manual; no automated timing test, no non-Mock camera swap test | tests/ | Test gap | Acceptance regressions undetected | Before Stage 2 |
| D14 | Deferred by decision: security, SOP, Power BI, Stage 2, 3D | INTAKE.md | Scope | n/a | Per roadmap |
- DEFERRED (user, 2026-12-04): GUI hardcodes device_001/baseline/cycle 0 (blocks baseline-vs-current; Stage 2). A1 margin 3-6 s accepted; lever settle_s (2.4 s per 0.1 s).
