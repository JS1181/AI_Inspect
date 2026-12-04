# Prompt A1: air-backend on laptop/PC (T3 + T4)

**Machine:** PC/laptop (Windows) | **Agent:** air-backend | **Model/effort:** Sonnet 5.5 / Medium | **Budget:** $35 | **Branch:** feat/orchestrator
Start: `git pull`, then paste the block into the session.

```
Project AI_Inspect, central repo https://github.com/JS1181/AI_Inspect (branch main). Run `git pull`, then `git checkout -b feat/orchestrator`.
Read .agents/planning/INTAKE.md, .agents/planning/TASKS.md and docs/contracts.md first. Do not re-ask answered questions.

Your tasks: T3 and T4.
T3: Turntable interface (src/ai_inspect/turntable/base.py), MockTurntable (mock.py, optional jitter), and ScanOrchestrator (src/ai_inspect/orchestrator/). Loop: rotate_to(i*15) -> sleep settle_s -> camera.flush() -> grab() -> save_frame, 24 frames. Log commanded vs reported pose. Always home/close on error. Tests in tests/test_orchestrator.py.
T4: Camera interface, MockCamera (synthetic frames) and OpenCVCamera with buffer flush, under src/ai_inspect/camera/. Tests in tests/test_camera.py. The Zebra CV60 is a later adapter; the orchestrator must not change for it (acceptance A3).

Rules:
- Follow docs/contracts.md exactly. If a contract must change, stop and tell me.
- Edit only: src/ai_inspect/turntable/{base,mock}.py, src/ai_inspect/orchestrator/**, src/ai_inspect/camera/**, tests/test_orchestrator.py, tests/test_camera.py. Do NOT touch revopoint.py, storage/, gui/ or docs.
- Use a fake Storage in tests; real storage comes from another session.
- Must run on Windows and Linux aarch64: pathlib, no OS-specific paths. No new dependencies without telling me.
- No safety work, no sharpness/motion-blur gate (dropped by the user).
- Keep context small; stop when tests pass.
- At the end: run pytest, commit with clear messages, push the branch, report what you built and test results.
- Usage reporting: every 15 min and at each milestone/commit, run /cost and write one line to .agents/usage/<your-branch>.log as `<UTC time> <session> <$ or tokens observed>` (commit and push it). If /cost is unavailable write UNKNOWN. Never estimate. The PM feeds these lines to the fiscal controller.
- Check-in: no polling loops. At the start of each task and after each commit/milestone, run `git fetch` and re-read .agents/planning/TASKS.md and any .agents/inbox/*.md for PM instructions; obey them. Log the /cost line (or UNKNOWN, never estimate) to your usage log at those points; push it at milestones.
```
