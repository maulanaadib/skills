# Team Mode: Multi-Developer Tracker & Conflict Rules

Solo projects edit `context/progress-tracker.md` directly. On a team of 2–8 engineers working on parallel features or milestones, two branches editing the same tracker lines create avoidable git merge conflicts. Use these conventions to keep `context/` the single source of truth without stepping on each other.

## 1. Claim Rows with Owner and Branch

Every `## In Progress` row names who owns it, which branch holds it, and when it started:

```markdown
- `04-payments` — @alice — branch: `feat/04-payments` — 2026-12-16T09:00Z
- `05-invoices` — @bob — branch: `feat/05-invoices` — 2026-12-16T09:15Z
```

Two developers never claim two features whose `## Named services and surfaces` overlap (shared schema, migration folder, lockfile, or route barrel) without coordinating first.

## 2. Zero-Conflict Drop-In Status Files (`context/status/`)

When multiple feature branches run concurrently inside a milestone, builders may write a tiny per-feature status file `context/status/<NN>-<slug>.md` on their own feature branch instead of editing `context/progress-tracker.md`:

```markdown
feature: 04-payments
owner: @alice
branch: feat/04-payments
status: completed
started: 2026-12-16T09:00Z
completed: 2026-12-16T11:20Z
tag: feat-04
note: Stripe webhook HMAC + idempotency key verified; 14 tests passing.
```

Because each feature owns its own file, parallel branches never collide on `progress-tracker.md`. At wave or milestone fan-in, `/selcy-sync` rolls completed `context/status/*.md` entries into `context/progress-tracker.md` and archives or deletes the rolled-up drop-in file. List ``_`context/status/` — will appear when used — `/selcy-implement` / `/selcy-sync`_`` in `## Context Bundle State` when team mode is enabled.

## 3. Resolving a `progress-tracker.md` Merge Conflict

If two branches do edit `context/progress-tracker.md` directly and git flags a conflict:

1. **`## Completed` and `## Session Notes`:** take the **union** of both sides (never drop a teammate's completed feature or session note).
2. **`## In Progress`:** keep every still-active teammate row; remove a row only if that feature moved to `## Completed` on the incoming branch.
3. **`## Architecture Decisions` / `## Open Questions`:** keep both sides, then run `/selcy-sync` immediately after the merge to verify manifest vs disk and detect standards drift.
4. **Never force-accept "ours" or "theirs"** on `progress-tracker.md`.

## 4. Optional One-Way Issue Tracker Mirroring

If the team tracks work in GitHub Issues or Jira, treat the issue tracker as a **read/write mirror of status**, never a second source of truth:

- Reference the issue number on the tracker row (`#42`) and in commit/PR titles.
- Update issue status from `progress-tracker.md` / milestone PR merges (`Closes #42, #43`).
- Do **not** build two-way spec sync between issues and `context/feature-specs/` — specs and standards live in git under `context/` so they are versioned alongside the code.
