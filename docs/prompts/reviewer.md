# Prompt Reviewer: air-reviewer (T8)

**Machine:** PC/laptop | **Agent:** air-reviewer | **Model/effort:** Sonnet 5.5 / Low (Medium if the diff is large) | **Budget:** $15 | **Branch:** none (read-only)
Start only after T7 is merged to main.

```
Project AI_Inspect, repo https://github.com/JS1181/AI_Inspect. Run `git pull`.
Read .agents/planning/INTAKE.md, TASKS.md and docs/contracts.md. Review all code on main (src/, tests/, scripts/) against docs/contracts.md and acceptance A1-A4.
Report findings only, file:line, severity-ranked: correctness bugs, contract deviations, Windows/aarch64 portability problems, missing tests for risky code (orchestrator error/homing paths, storage integrity), unneeded complexity.
Also write a short technical-debt register (shortcuts, TODOs such as the unverified Zebra brand file, camera abstraction gaps) to .agents/planning/DEBT.md. That is the only file you may edit.
Do not fix code, and do not review deferred scope (security, SOP, Power BI, Stage 2). Keep the report compact.
- Usage reporting: every 15 min and at each milestone/commit, run /cost and write one line to .agents/usage/<your-branch>.log as `<UTC time> <session> <$ or tokens observed>` (commit and push it). If /cost is unavailable write UNKNOWN. Never estimate. The PM feeds these lines to the fiscal controller.
- Check-in: no polling loops. At the start of each task and after each commit/milestone, run `git fetch` and re-read .agents/planning/TASKS.md and any .agents/inbox/*.md for PM instructions; obey them. Log the /cost line (or UNKNOWN, never estimate) to your usage log at those points; push it at milestones.
```
