# Lightweight One-Page Threat Model (STRIDE)

Run this **only** for features or milestones that touch **authentication, authorization, personal data (PII), payments/money, file uploads, webhooks, or external integrations**. For UI-only or pure display features, record `Threat model: n/a — no trust-boundary, PII, auth, or money surface` in `docs/CHECK.md` and move on.

The goal is basic, auditable security evidence (enough for client handoffs, small teams, and basic personal-data / payment protection — not a 40-page enterprise compliance binder).

## Step 1: Run the Mechanical Scan First

```bash
python3 <skill-dir>/scripts/security-scan.py "<project-dir>" --write-check-md docs/CHECK.md
```

- Any leaked secret or tracked `.env` file is an immediate **blocks close** finding. Never commit past it.
- Any dependency vulnerability at or above `--fail-on high` is either upgraded in this feature (if introduced here) or recorded in `context/debt.md` with owner `foundation` and an explicit mitigation/deadline.
- Never paste raw secret values into `docs/CHECK.md`, `context/debt.md`, or chat — always `<REDACTED>`.

## Step 2: Fill the One-Page STRIDE Table (in `docs/CHECK.md`)

Walk the trust boundary this feature crosses (untrusted client → API → DB/external provider) and answer each row in one line — naming the **concrete control** in code or recording a `debt.md` gap:

| Threat (STRIDE) | Surface in this feature | Concrete control (file/handler) or open gap |
| --- | --- | --- |
| **Spoofing** (impersonating another user/webhook) | e.g., session cookie, JWT, webhook signature | e.g., `src/auth/session.ts` verifies HttpOnly signed cookie; Stripe HMAC verified before parsing |
| **Tampering** (modifying params, IDs, prices, roles) | e.g., body fields, price/total, role field | e.g., server re-computes totals from DB; allowlisted schema via Zod (`src/schemas/order.ts`) |
| **Repudiation** (no trail of sensitive mutations) | e.g., login, role change, payment, delete | e.g., structured audit log (`actor_id`, `action`, `target_id`, `ts`, no PII/secrets) |
| **Information Disclosure** (IDOR, PII leak, stack traces) | e.g., `GET /orders/:id`, error envelope, logs | e.g., query scoped by `user_id = session.userId`; errors use `error-handling.md` envelope |
| **Denial of Service** (unbounded query/upload/auth brute force) | e.g., login endpoint, search, file upload | e.g., rate limit on `/auth/login`, pagination cap (`max=100`), upload size/MIME check |
| **Elevation of Privilege** (user reaches admin or other tenant) | e.g., admin route, tenant-scoped resource | e.g., `requireRole("admin")` middleware + integration test proving 403 for standard user |

## Step 3: Route Unmitigated Gaps

- **Gap inside this feature's own spec or `security-standards.md`** → blocks close; fix via `/selcy-implement` before merging.
- **Pre-existing gap outside this feature's diff** → record via `/selcy-debt` with `owner:`, `evidence`, and `impact` rather than expanding this feature's scope.
- **Accepted risk (e.g., prototype tier without rate limiting yet)** → record as a paired `shortcut:` comment + `context/debt.md` row naming the ceiling and upgrade trigger (e.g., *"add Redis rate limiter before public launch"*).
