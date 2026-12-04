# Broadcast to all sessions (Jetson included)
Follow docs/prompts/pm-update-all.md now: git pull, re-read TASKS.md S1, KANBAN.md, your prompt; check in every 60 s; log /cost to .agents/usage/<branch>.log; reply once with your latest /cost and status. Delete nothing here; PM removes this file when done.

UPDATE: sessions cannot self-poll. Start `/loop 1m <check-in prompt>` from docs/prompts/pm-update-all.md (section "If you cannot check in on your own"). Use 5m if you cannot run it on a cheap model.
