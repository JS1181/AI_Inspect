# Prompt A2: air-backend on laptop/PC (T5, then T6)

**Machine:** PC/laptop (Windows) | **Agent:** air-backend | **Model/effort:** Sonnet 5.5 / Medium | **Budget:** $25 | **Branch:** feat/storage-gui
Start: `git pull`, then paste the block into the session. Runs in parallel with A1; T6 waits for the A1 merge.

```
Project AI_Inspect, central repo https://github.com/JS1181/AI_Inspect (branch main). Run `git pull`, then `git checkout -b feat/storage-gui`.
Read .agents/planning/INTAKE.md, .agents/planning/TASKS.md and docs/contracts.md first. Do not re-ask answered questions.

Tasks: T5 now; T6 only after feat/orchestrator is merged to main (git pull to check).
T5: Storage under src/ai_inspect/storage/: SQLite schema v1 per docs/contracts.md (device, test_session, scan, frame, schema_version), layout <root>/<device_id>/<session_id>/<scan_id>/frame_NN.png, and scan.json sidecar. Implement create_scan, save_frame, finalize_scan. Tests in tests/test_storage.py. Sidecar mirrors scan+frame rows plus schema_version so later server sync is a copy.
T6: Minimal one-button GUI in src/ai_inspect/gui/ plus src/ai_inspect/__main__.py: Scan button + progress, calling ScanOrchestrator only. Check PySide6 installs on Windows and Jetson aarch64; if aarch64 cannot be confirmed use tkinter and record the result in TASKS.md risk R3. Develop against mocks. Zebra branding applies but the brand file is unverified: neutral styling, add a TODO.

Rules:
- Follow docs/contracts.md; if a contract must change, stop and tell me.
- Edit only: src/ai_inspect/storage/**, tests/test_storage.py, src/ai_inspect/gui/**, src/ai_inspect/__main__.py (and the R3 note in TASKS.md). Do NOT touch turntable/, camera/, orchestrator/ or other docs.
- Windows + Linux aarch64 compatible, pathlib. No new dependencies without telling me.
- No images or *.db in git.
- Stop when tests pass. At the end: run pytest, commit, push branch, report built items, results and the GUI toolkit decision.
- Usage reporting: every 15 min and at each milestone/commit, run /cost and write one line to .agents/usage/<your-branch>.log as `<UTC time> <session> <$ or tokens observed>` (commit and push it). If /cost is unavailable write UNKNOWN. Never estimate. The PM feeds these lines to the fiscal controller.
- Check-in: no polling loops. At the start of each task and after each commit/milestone, run `git fetch` and re-read .agents/planning/TASKS.md and any .agents/inbox/*.md for PM instructions; obey them. Log the /cost line (or UNKNOWN, never estimate) to your usage log at those points; push it at milestones.
```
