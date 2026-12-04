# PM update broadcast (paste into any session, incl. Jetson)
Also read by sessions at every 60 s check-in. Latest version on main.

```
PM update: run `git pull`, then re-read .agents/planning/TASKS.md (standing task S1), .agents/planning/KANBAN.md, docs/prompts/<your prompt>.md and any .agents/inbox/*.md. Obey any changes; if something conflicts with your current work, finish your current commit and tell me. Check in every 60 s (git fetch, re-read TASKS.md and the inbox). Log /cost (or UNKNOWN, never estimate) to .agents/usage/<your-branch>.log at each check-in, pushing every 15 min and at milestones. Owned files and contracts are unchanged. Reply once with your latest /cost figure and current task status.
```

## If you cannot check in on your own (agents cannot self-wake)
Idle sessions do not poll. Start a background loop instead. Paste this into your session:

```
/loop 1m Check-in: git fetch; read .agents/inbox/*.md and .agents/planning/TASKS.md for PM changes; append `/cost` (or UNKNOWN, never estimate) to .agents/usage/<your-branch>.log. Output one line "no change" if nothing new. If PM instructions appear, stop the loop output and act on them.
```

Cost rules: the loop prompt must stay this short, produce a one-line reply when nothing changed, and read only the files named. If your session cannot run it on a cheap model (Haiku/low), keep /loop at 5m instead of 1m and tell PM. Push the usage log every 15 min and at milestones, not every tick.
