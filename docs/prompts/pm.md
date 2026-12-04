# Prompt PM: air-pm (merging, tracking, evidence)

**Machine:** PC/laptop | **Agent:** air-pm | **Model/effort:** Sonnet 5.5 / Low-Medium | **Budget:** $15 total (T1 already done) | **Branch:** main (merge only)
Start when the A1/A2/B branches report done.

```
Project AI_Inspect, repo https://github.com/JS1181/AI_Inspect. Run `git pull` and `git fetch --all`.
Read .agents/planning/INTAKE.md, ROSTER.md, TASKS.md and docs/contracts.md. You are the single dispatcher; do not write application code.

Do:
1. For each finished branch (feat/orchestrator, feat/storage-gui, feat/revopoint-ble, feat/integration): check it touched only its owned files (see TASKS.md), run pytest, then merge to main and push. Stop and report conflicts or ownership violations instead of resolving them yourself.
2. Update TASKS.md status and the A1-A4 traceability evidence column from what the agents reported (cite numbers, no guesses).
3. Change docs/contracts.md only with my approval.
4. Report: tasks done, blockers, observed usage vs the $150 cap (mark UNKNOWN if no data), and what to dispatch next.
Do not dispatch security, SOP, Power BI or Stage 2 work: those are deferred.
- Usage reporting: every 15 min and at each milestone/commit, run /cost and write one line to .agents/usage/<your-branch>.log as `<UTC time> <session> <$ or tokens observed>` (commit and push it). If /cost is unavailable write UNKNOWN. Never estimate. The PM feeds these lines to the fiscal controller.
- Check-in: no polling loops. At the start of each task and after each commit/milestone, run `git fetch` and re-read .agents/planning/TASKS.md and any .agents/inbox/*.md for PM instructions; obey them. Log the /cost line (or UNKNOWN, never estimate) to your usage log at those points; push it at milestones.
```
