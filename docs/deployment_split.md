# Machine split (v0.1) — central repo: github.com/JS1181/AI_Inspect (branch main)

## Workflow
Both machines clone the repo, work on branches, push/pull via GitHub. Agents on each machine follow .agents/planning/TASKS.md and own disjoint files (see task owned-files) to avoid merge conflicts. Pull before starting, push at task end. Captured data and *.db are NOT in git.

## Runs on PC / laptop (Windows) — dev + test, no hardware
- contracts, schema, storage (SQLite, sidecar) — T1, T5
- MockTurntable, MockCamera, ScanOrchestrator + unit tests — T3, T4(mock)
- GUI layout/logic dev against mocks (toolkit must be pip-installable on both Win and Jetson aarch64) — T6
- docs, planning, review, later Stage 2 algorithm dev on sample images (diffing, alignment; SAM prototyping if GPU present)

## Must run on Jetson Thor (Linux aarch64, JetPack) — hardware/GPU
- RevopointTurntable BLE driver validation (needs BlueZ + physical turntable) — T2
- OpenCVCamera/V4L2 on real webcam, later Zebra CV60 adapter — T4 hardware verification
- Timing run (24 frames < 60 s) and repeatability — T7 / A1, A2
- Stage 2 GPU inference: SAM / model training (CUDA/TensorRT builds are Jetson-specific)
- Final deployed app + offline operation check (A4)

## Notes
- BLE code may be written on PC (bleak works on Windows) but T2 acceptance requires the Jetson, and BLE stack differs (BlueZ). Prefer doing the spike on whichever machine the turntable is physically attached to; confirm.
- Pin dependencies in pyproject; verify each new dep has aarch64 wheels before adopting (risk R3).
- Same tests must pass on both OS (use pathlib, no Windows-only paths).
