# Architecture Context

## Stack

| Layer | Technology | Role |
| --- | --- | --- |
<STACK_TABLE_ROWS>

## System Boundaries

<SYSTEM_BOUNDARY_BULLETS>

## Storage Model

<STORAGE_MODEL_BULLETS>

## Auth and Collaboration Model

<AUTH_MODEL_BULLETS>

## Invariants

<INVARIANT_NUMBERED>

## Environment Variables

<ENV_VAR_TABLE>

The canonical list, decided once in Stage 5c so every feature uses the same names. A feature that needs a new variable adds a row here first, it never invents a name in its own spec.

| Variable | Purpose | Dev value | Production value |
| --- | --- | --- | --- |
<ENV_VAR_ROWS>

Rules:
- Dev values live in the dev env file Stage 5c named (`.env.local` for Next.js), which is gitignored.
- Production values live on the hosting dashboard, never in the repo.
- A variable with no production value yet is written `not provisioned yet`, never left blank, so a missing secret is visible instead of silently `undefined`.

## Service level targets

Decided once per project in Stage 3d, so every feature spec, every postmortem, and every deploy decision quotes the same numbers instead of each inventing its own. The names in the first column come from `## System Boundaries` above — one row per service that the product depends on, not one per feature.

| Service | SLO | Window | Error budget | Who spends it |
| --- | --- | --- | --- | --- |
<SLO_TABLE_ROWS>

Rules:
- **One number per service.** "99% of requests succeed within 500 ms" is an SLO; "fast" is an adjective. Availability or latency, not both — a service with two numbers has none, because a breach of either is a breach.
- **The error budget is arithmetic, not a goal.** 99% availability over a 28-day window is ~7 hours of downtime; 99.9% is ~40 minutes. Write the computed number, not a percentage again — the budget in hours is what makes the trade real at a planning meeting.
- **`none yet (tier: ...)` is a valid row.** A prototype with no users has no SLO, and a decorative number invented to fill the table is debt, not a target. Say `none yet` and the tier that will force the decision; an honest empty row is readable, a fake one is not.
- **The budget is the permission to ship.** When the budget is spent, the next feature is not new functionality — it is reliability work. `testing-standards.md`'s Definition of Done ties here: a feature that pushes a service over its budget is not done, even when its tests are green.
- **A breach is a postmortem trigger, not a dashboard color.** When a service goes under its SLO for the window, `selcy-debt`'s postmortem section is the artifact that results — the SLO is what gives that section its unit of impact.

## Production Readiness Targets

Set once in Stage 5c from `selcy-sdd/references/production-readiness.md` (write `n/a (<reason>)` for surfaces that do not apply, e.g. CLI-only or prototype tier):

| Surface | Target / Policy | How Verified |
| --- | --- | --- |
| **Observability** | Structured logs (`request_id`, no PII/secrets), `/healthz`, alert sink | `/selcy-check verify`, `/selcy-deploy` |
| **Performance budget** | p95 API latency, list pagination cap, Web LCP/INP/CLS (if UI) | `/selcy-check verify`, load/browser check |
| **Accessibility** | WCAG 2.1 AA baseline (keyboard, labels, contrast, 390px) or `n/a` | `/selcy-check verify` |
| **DB migrations** | Expand/contract additive-first + tested rollback or forward-fix plan | `/selcy-deploy` rollback audit |
| **Feature flags** | Kill switch required for auth/billing/high-risk changes (tested OFF) | `/selcy-deploy` rollback audit |

<PRODUCTION_READINESS_NOTES>


