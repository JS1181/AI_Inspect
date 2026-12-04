# Question from fiscal-controller (2026-12-04)

**What:** Which file should the fiscal-controller usage log use, and may I push it?
My prompt (docs/prompts/fiscal-controller.md) says "Branch: none". The log path is `.agents/usage/<branch>.log`, and my session is on `main`, which the PM merges to. Lines are currently appended to `.agents/usage/main.log` but NOT committed or pushed, so the 15-minute push is overdue.

**Options:**
1. Push `.agents/usage/main.log` to `main` (shared with PM-dispatcher's lines).
2. Use `.agents/usage/fiscal-controller.log` and push it to `main`.
3. Keep logging locally only until T8, when the fiscal check runs.

**Recommendation:** Option 2. It keeps the fiscal lines separate from PM lines and avoids mixing my lines into a file another session appends to.

**Status:** Fiscal check is pending (T8, needs T7). Latest /cost: UNKNOWN. No task is assigned to fiscal-controller in TASKS.md. No timed loops are running; the cron job was cancelled.
