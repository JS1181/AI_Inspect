# Prompt B: air-backend on Jetson Thor (T2, then T4-hardware + T7)
**Machine:** Jetson Thor | **Agent:** air-backend | **Model/effort:** Phase 1 Opus 5.5 / High; Phase 2 switch to Sonnet 5.5 / Medium | **Budget:** $30 + $22 reserve (ask first), $5 Phase 2 | **Branch:** feat/revopoint-ble

Paste the block below into the Jetson air-backend session after `git pull`.

```
Project AI_Inspect, central repo https://github.com/JS1181/AI_Inspect (branch main). Run `git pull`, then `git checkout -b feat/revopoint-ble`.
Read .agents/planning/INTAKE.md, .agents/planning/TASKS.md, docs/contracts.md and docs/deployment_split.md first. Do not re-ask answered questions.
You run on the Jetson AGX Thor (Linux aarch64, latest JetPack). The Revopoint dual-axis turntable is physically attached to this machine. The app runs 100% offline in the lab; internet may be unavailable, so check dependency availability early.

Phase 1 - T2 (CRITICAL PATH, budget $30 plus up to $22 reserve; tell me before using the reserve):
- Discover the Revopoint dual-axis turntable over BLE (bleak, BlueZ), find the write characteristic, and rotate to an absolute angle. Prove step-and-settle: 24 steps of 15 degrees for a full 360, returning to 0.
- Protocol is undocumented. Try in order: (1) the official Revopoint SDK/app docs if any are available offline, (2) GATT enumeration and careful experiments, (3) HCI/BLE sniffing of the official app. Do not send unknown writes in a fast loop; the device is a motor.
- Implement RevopointTurntable in src/ai_inspect/turntable/revopoint.py following the Turntable contract in docs/contracts.md exactly (connect, close, home, rotate_to(deg) -> PoseResult, blocking until motion completes, TurntableError on failure). reported_deg is None if the device gives no feedback.
- Write docs/ble_protocol.md (address/name, services, characteristics, command format, speed/timing, quirks) and scripts/ble_spike.py (standalone demo).
- Measure and record: time per 15 degree step, and pose repeatability (commanded vs reported if available, or visual check).
- If the protocol cannot be cracked within budget, STOP and report options; do not keep burning budget.

Phase 2 - after the laptop branches (feat/orchestrator, feat/storage-gui) are merged to main (git pull to check):
- T4 hardware check: run OpenCVCamera on the real webcam (V4L2); note device index, resolution, buffer flush behavior. Report; fix only inside src/ai_inspect/camera/ if broken and tell me.
- T7: src/ai_inspect/config.py (select mock/real devices), README.md, then one real scan: 24 frames, timing recorded against the under-60-second target (A1), repeatability (A2), offline run (A4). Record results in .agents/planning/TASKS.md evidence column.
- Record whether PySide6/GUI deps actually install on aarch64 (risk R3).

Rules:
- Edit only: src/ai_inspect/turntable/revopoint.py, docs/ble_protocol.md, scripts/ble_spike.py in Phase 1; src/ai_inspect/config.py, README.md and the TASKS.md evidence column in Phase 2. Do NOT edit base.py, mock.py, orchestrator/, storage/ or gui/. If a contract must change, stop and tell me.
- Python 3.11+, pathlib, no Windows-only code. No new dependency without checking aarch64 wheels and telling me. Put bleak under the optional "ble" extra in pyproject.toml only if needed (tell me).
- No safety/e-stop work, no motion-blur or sharpness gate (dropped by the user). Lighting is ambient and fixed.
- No captured images or *.db in git.
- Commit often with clear messages and push the branch; at the end report what works, measured numbers and any blockers.
- Usage reporting: every 15 min and at each milestone/commit, run /cost and write one line to .agents/usage/<your-branch>.log as `<UTC time> <session> <$ or tokens observed>` (commit and push it). If /cost is unavailable write UNKNOWN. Never estimate. The PM feeds these lines to the fiscal controller.
- Check-in: no polling loops. At the start of each task and after each commit/milestone, run `git fetch` and re-read .agents/planning/TASKS.md and any .agents/inbox/*.md for PM instructions; obey them. Log the /cost line (or UNKNOWN, never estimate) to your usage log at those points; push it at milestones.
```
