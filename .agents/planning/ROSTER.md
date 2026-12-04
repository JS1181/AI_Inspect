# AI_Inspect Roster (v0.1) — APPROVED 2026-12-04

## Active now (Stage 1)
Models: Jetson T2 Opus 5.5/High then Sonnet/Medium; laptop backend Sonnet/Medium; PM Sonnet/Low-Med; Reviewer Sonnet/Low; Fiscal Haiku/Low. Spin-up prompts: docs/prompts/*.md

| Role | Why | Trigger | Deliverables | Owned files | Model/effort | Budget |
|---|---|---|---|---|---|---|
| PM (also wears architect + requirements hats) | single dispatcher, contracts, traceability | now | task list, contracts.md, schema | .agents/, docs/contracts.md | sonnet / low-med | $15 |
| Backend (also embedded + GUI hats for Stage 1) | BLE, camera, orchestrator, storage, minimal GUI | after contracts | app code, mocks, tests | src/, tests/ | sonnet / medium | $95 |
| Reviewer (also tech-debt owner) | one diff review at end of Stage 1 | stage-1 code complete | findings | none | sonnet / low | $15 |
| Fiscal controller | cap enforcement | milestones | GREEN/WARN/HOLD | none | haiku / low | $3 |
Reserve: $22 (BLE spike overrun).  Total cap $150.

## Deferred
- Frontend/UX (Stage 2 timeline GUI; Zebra branding applied then, pending guideline file)
- Database (Stage 2 defect tables; architect hat covers Stage 1 schema)
- QA (Stage 2 acceptance; Stage 1 uses automated tests + one manual HW run)
- Docs (README only in Stage 1, by backend)
- Security (before server sync/release; budget separately)
- SOP (mandatory release role; activates at first release; none for POC)
- Power BI dashboard (post first live release)

## Not required
Standing CI/CD agent, separate UX advisor, separate embedded agent (no safety scope).

## Sequence
1 PM/architect: contracts + schema + repo skeleton (small)
2 Backend: BLE spike on real turntable (critical path) ; in parallel mock-based orchestrator + camera + storage
3 Backend: minimal GUI one-button scan; integrate
4 Reviewer diff; fiscal check; Stage 1 demo
Gate: fiscal check after step 2 and at end.
