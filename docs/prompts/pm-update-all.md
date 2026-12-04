# PM update broadcast (paste into any session, incl. Jetson)
Latest version on main. No polling loops: sessions check at task start and at each commit/milestone, or when the user asks.

```
PM update: run `git pull`, then re-read .agents/planning/TASKS.md (standing task S1), .agents/planning/KANBAN.md, docs/prompts/<your prompt>.md and any .agents/inbox/*.md. Obey any changes; if something conflicts with your current work, finish your current commit and tell me. Do NOT run /loop or any timed polling. Check `git fetch` + the inbox at task start and after each commit/milestone. Log /cost (or UNKNOWN, never estimate) to .agents/usage/<your-branch>.log at those points, pushing at milestones. Owned files and contracts are unchanged. Reply once with your latest /cost figure and current task status.
```
