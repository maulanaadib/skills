# Production Readiness Checklists

Reference checklists for `/selcy-sdd` Stage 5c, `/selcy-implement`, `/selcy-check`, and `/selcy-deploy`. Pick the bars that match the project tier once at planning time and record them in `context/architecture-context.md` under `## Production Readiness Targets`. An item that does not apply (e.g., prototype tier or CLI-only app) is recorded explicitly as `n/a (<reason>)`, never silently dropped.

## 1. Observability & SLO Linkage

Ties directly to `## Service level targets` in `architecture-context.md` and `error-handling.md`:

- [ ] **Structured logs** (JSON or key=value) on all critical paths: `ts`, `level`, `request_id`/`trace_id`, `route`/`job`, `duration_ms`, `status`/`error_code`.
- [ ] **Zero PII or secrets in logs** — redact tokens, cookies, passwords, emails/phones where required.
- [ ] **Health endpoint** (`/healthz` or `/readyz`) checks critical dependencies (DB connectivity, required env vars present) without leaking secrets.
- [ ] **Graceful shutdown (`SIGINT`/`SIGTERM`)** closes HTTP listeners (draining in-flight requests) and flushes/closes DB handles cleanly instead of abrupt process exit.
- [ ] **HTTP defense-in-depth**: sets `X-Content-Type-Options: nosniff`, `X-Frame-Options` / `Content-Security-Policy`, `Referrer-Policy`, `Secure` session cookies in production, and hard request-body size caps (`413` with immediate stream abort).
- [ ] **Error & latency visibility** — unhandled exceptions and 5xx rates are captured and mapped to the service's SLO error budget (`selcy-debt` postmortem triggers on breach).
- [ ] **Alerting destination named** (email, Slack/Discord/Telegram, or hosting monitor) for production targets — an alert nobody receives is not an alert.

## 2. Performance Budgets

Measure before optimizing; set concrete ceilings for production user flows:

- [ ] **Web Core Web Vitals targets** (UI apps): LCP <= 2.5s, INP <= 200ms, CLS <= 0.1 on throttled mobile/desktop test profile.
- [ ] **API latency ceiling** (matches SLO table): p95 response time stated for hot endpoints; no unbounded `SELECT *` or N+1 queries on list endpoints (pagination enforced with max page size).
- [ ] **Bundle & asset hygiene**: no accidentally shipped dev tools/source maps in public prod bundles unless intended; images sized and lazy-loaded below the fold.
- [ ] **Background/slow work off the request thread**: emails, exports, webhooks, and heavy imports run asynchronously or with explicit timeouts + retry backoff.

## 3. Accessibility (WCAG 2.1 AA Baseline for Web UI)

Applies to any project with user-facing web UI:

- [ ] **Semantic HTML & landmarks**: `<main>`, `<nav>`, `<header>`, real `<button>`/`<a>` elements (no clickable `<div>` without role and keyboard handler), single logical heading hierarchy.
- [ ] **Full keyboard navigation**: every interactive flow reachable via `Tab`/`Enter`/`Escape`, visible focus ring, modals trap focus and restore it on close.
- [ ] **Labels & error announcements**: every form input has an explicit `<label>`, validation errors link via `aria-describedby` or live regions (`role="alert"`).
- [ ] **Contrast & responsive zoom**: text contrast >= 4.5:1 (3:1 large text/UI components), usable at 390px mobile and 200% zoom without horizontal overflow.

## 4. Safe Database Migrations (Expand / Contract)

Additive migrations are cheap; destructive ones break live rollbacks:

- [ ] **Expand first**: add new columns/tables nullable or with safe defaults; deploy code that reads/writes both old and new shapes if zero-downtime is required.
- [ ] **Backfill separately**: run large backfills in idempotent batches outside the request path, not inside a table-locking DDL migration.
- [ ] **Contract later**: drop old columns/tables only in a later release after the previous version is no longer serving traffic.
- [ ] **Tested rollback / down-plan**: every migration has either a tested down script or an explicit written forward-fix + backup restore procedure (see `/selcy-deploy` Rollback item 10).
- [ ] **Zero-lock awareness**: avoid full-table rewrites on large tables without `CONCURRENTLY` / online DDL where the DB supports it.

## 5. Feature Flags & Safe Rollout

For high-risk features (auth rewrites, billing, data migrations, new external integrations):

- [ ] **Kill switch exists** (env var or flag store) so the feature can be disabled in seconds without a full redeploy.
- [ ] **Tested OFF as well as ON**: staging verifies the fallback path when the flag is off (an untested kill switch is a hidden outage).
- [ ] **Expiry / cleanup recorded**: add a `shortcut:` marker or tracker note naming when the temporary flag should be deleted once rollout stabilizes so dead flag branches do not rot in the codebase.
