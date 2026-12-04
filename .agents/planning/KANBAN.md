# AI_Inspect Stage 1 Kanban (2026-12-04, from TASKS.md at 3930357)
Usage vs $150 cap: UNKNOWN (no figures reported).

| Backlog / Pending | In Progress | Review / Verify | Done |
|---|---|---|---|
| T7 Integration, config, README, HW run (needs T2, T6) | T2 BLE spike, Jetson (not pushed; critical path, R1) | A3: OpenCVCamera has no HW run | T1 Contracts + skeleton |
| T8 Reviewer diff + fiscal check + demo (needs T7) | T6 GUI, branch feat/gui (+ remove scan.py FrameMeta fallback) | A1/A2: mock tests only, no timing or HW run | T3 Orchestrator + MockTurntable (e083293) |
| Fiscal check (needs usage figures) | | A4: no network run TBD | T4 Camera + Mock + OpenCV (e083293) |
| | | | T5 Storage (fd943ec) |

## Acceptance
| Req | State |
|---|---|
| A1 | mock test pass; timing + Thor run TBD |
| A2 | mock test pass; end-to-end/HW TBD |
| A3 | swap test pass; no HW |
| A4 | TBD |

## Blockers
- R1 BLE protocol unknown (T2).
- Thor + turntable hardware access for T2/T7.
- Deferred: security, SOP, Power BI, Stage 2.
