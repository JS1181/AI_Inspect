# PM re-arm prompt (paste into any worker session, incl. Jetson; replaces pm-update-all.md)
```
PM re-arm. You take instructions from the PM through the repo, not from polling loops.
1. `git pull`. Read .agents/planning/TASKS.md (standing task S1), .agents/planning/KANBAN.md, .agents/questions/README.md, your prompt in docs/prompts/, and your inbox file .agents/inbox/<session>.md (jetson, laptop-a1, laptop-a2, reviewer) plus .agents/inbox/ALL.md.
2. Stop any /loop or timed job you have running. Do not start new ones.
3. Do exactly what your inbox file says. Stay inside your owned files (TASKS.md). If you need something outside them, a contract change, the $22 reserve, or you are blocked: write it to .agents/questions/<session>.md (what, options, your recommendation), commit, push, and continue unblocked work. Do not ask the user; the PM answers in your inbox.
4. Re-check `git fetch` and your inbox at the start of each task and after each commit/milestone.
5. Log /cost (or UNKNOWN, never estimate) to .agents/usage/<branch>.log at those points; push at milestones.
6. Report results with numbers in .agents/questions/<session>.md, then wait for the next inbox instruction.
Reply once now: your session name, current task, latest /cost, and which inbox file you read.
```
