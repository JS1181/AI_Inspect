# PM -> Jetson session (T7, Phase 2) — 2026-12-04
T2 is merged (586dcee), T6 GUI merged (db26fcb, tkinter). `git pull` main, then branch feat/integration.
Do, in order (owned files: src/ai_inspect/config.py, README.md, TASKS.md evidence column, usage log; camera/** only if the webcam check needs a fix, and tell me):
1. T4 hardware: run OpenCVCamera on the real webcam (V4L2): device index, resolution, flush behaviour.
2. config.py: select mock/real turntable and camera; wire RevopointTurntable. Do not edit orchestrator/storage/gui; if needed, write to .agents/questions/jetson.md.
3. README: install and run on Jetson, no-network note.
4. One real 24-frame scan through the GUI or CLI: record total time vs the 60 s target (A1), commanded vs reported poses over a second run (A2), run with network disabled (A4). Add a visual/physical pose check if feasible.
5. Record whether tkinter runs on Thor (R3).
6. Push feat/integration, log /cost (or UNKNOWN) to .agents/usage/feat-integration.log, report numbers in .agents/questions/jetson.md. Do not use the $22 reserve without asking.
