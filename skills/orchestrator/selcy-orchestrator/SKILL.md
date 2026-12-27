---
name: selcy-orchestrator
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent
description: "Universal end-to-end SELCy orchestrator for any AI coding agent (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes): auto-detects host and pipeline stage, guides optional brainstorm/PRD and SDD interactively, enforces upfront-all or per-feature UI design approval, automates the per-feature build loop unattended via universal JSON state (or optional Hermes kanban DAG cards) delegating @selcy-implement, independent @selcy-check review, and independent @selcy-test via native subagents or opencode run / runner.py, resumes interrupted build sessions, runs up to two @selcy-debug fix rounds on contract-defined bugs, blocks on owed decisions, opens a milestone PR, and offers optional deploy. Use when orchestrating a SELCy project end to end or automating an approved /selcy-sdd, /selcy-audit, or /selcy-sdd change bundle."
---

# selcy-orchestrator — Universal End-to-End SELCy Manager

## Overview

The single entry-point manager above the SELCy skill suite, designed for **every AI coding agent** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, and Hermes). It detects where the project sits in the lifecycle, runs **human-gated stages** directly in conversation (Brainstorm, SDD/Audit/Change, design approval, milestone PR merge, optional Deploy), and delegates **code-writing and code-reviewing stages** to isolated workers (`../wt-<NN>` worktrees via native subagents, Orca workers, or `scripts/runner.py`) enforced by zero-token mechanical gates (`scripts/orch-state.py`, `scripts/wave-plan.py`, `scripts/verify-gate.py`, `scripts/milestone-git.py`).

By default, durable execution state lives in **`context/.orchestrator-state.json`** (managed by `scripts/orch-state.py`). **Hermes Kanban** is supported purely as an optional background adapter ([references/hermes-kanban-backend.md](references/hermes-kanban-backend.md)) when running inside Hermes with kanban enabled.

## When to Use

- You want one guided, end-to-end SELCy run from a rough idea (`docs/prd.md`) or empty folder through SDD, UI prototyping, delegated parallel implementation, independent distinct-model review, milestone PR, and optional deploy.
- After `/selcy-sdd`, `/selcy-audit`, or `/selcy-sdd change` produces an approved `context/` bundle and you want autonomous multi-feature wave execution.
- Automatically when an optional Hermes gateway dispatcher spawns a worker tick for a `ready` kanban card.

**When NOT to use:**

- One-file edits, typo fixes, or throwaway spikes (skip SELCy completely).
- You want to invoke `/selcy-implement NN` manually one chat at a time without wave automation.
- Diagnosing or recovering a stalled orchestration run from the outside (use `/selcy-orchestrator-ops`).

## Step 0: Auto-Detect Host, Tools, and Pipeline Stage

Always run the deterministic detector first — never guess whether Hermes, Orca, T3 Code, runners, or `context/` are present:

```bash
python3 <skill-dir>/scripts/orch-state.py detect "<project-dir>"
```

1. **Host & state backend:** `hermes_kanban_active: true` → offer [references/hermes-kanban-backend.md](references/hermes-kanban-backend.md) alongside `context/.orchestrator-state.json`; otherwise use **universal JSON state** (`context/.orchestrator-state.json`) automatically without mentioning Hermes commands.
2. **Delegation adapter:** follow [references/delegation-backends.md](references/delegation-backends.md) to pick Native Subagent, Orca Workers, or `scripts/runner.py` (`opencode`, `claude`, `agy`, `codex`, `gemini`) — confirm once with the engineer and record via `scripts/orch-state.py init`.
3. **Smart pipeline entry:** route directly to the detected `pipeline.stage`:
   - `empty` → ask once whether to run **Stage 0 (`/selcy-brainstorm` → `docs/prd.md`)** or jump straight to **Stage 1 (`/selcy-sdd` / `/selcy-sdd lite` / `/selcy-audit` / `/selcy-sdd change`)**.
   - `prd-only` → start at **Stage 1** reading `docs/prd.md`.
   - `needs-bootstrap` → run **Phase A** ([references/phase-a-bootstrap.md](references/phase-a-bootstrap.md)).
   - `needs-upfront-design` → run **Stage 2** (`/selcy-design full` + engineer approval) before any implementation.
   - `ready-for-waves` → run **Phase B** (`B0`–`B4`) per wave.
   - `ready-for-milestone-review` / `ready-for-finish` → jump to **Stage 4–5**.

## End-to-End Lifecycle: Direct vs Delegated Boundaries

Human decisions stay interactive inside the orchestrator; implementation, debugging, testing, and independent review are **always delegated** to isolated fresh contexts.

| Stage | Skill / Action | Executed By | Mandatory Gate / Brake |
| --- | --- | --- | --- |
| **0. Brainstorm** *(optional)* | `/selcy-brainstorm` → `docs/prd.md` | **Direct in orchestrator** | Engineer approves MVP scope & non-goals |
| **1. Contract Bundle** | `/selcy-sdd`, `/selcy-audit`, or `/selcy-sdd change` | **Direct in orchestrator** | Engineer approves plan + locks `design cadence: upfront-all \| per-feature` + `verify-gate.py --mode bootstrap` |
| **2. UI Design Prototypes** *(UI features only)* | `/selcy-design full` (`upfront-all`) or `/selcy-design NN` (`per-feature`) | **Direct (if host MCP) or Delegated worker** | `check-design-artifact.py` passes + **explicit engineer approval** recorded via `orch-state.py approve-design` |
| **3. Wave Implementation & Debug** | `/selcy-implement NN`, up to 2× `/selcy-debug`, `/selcy-sync` | **Delegated worker** (`../wt-<NN>`, 1 feature = 1 worker) | `verify-gate.py pre-build` & `post-build` + `milestone-git.py merge-feature` + **Progressive Validation Packet** |
| **4. Distinct-Model Review, Parity & Test** | `/selcy-check review milestone <slug>`, `verify`, `security`, risk-triggered `/selcy-test` | **Delegated fresh worker (`review:` ≠ `build:`)** | `0` open `blocks-close` + `Reviewer-Model != build` + `check-design-artifact.py --verify-live-css` + all DoD answered |
| **5. Milestone PR** | `milestone-git.py finish` | **Direct in orchestrator** | Opens 1 PR `milestone/<slug>` → `main` and **STOPS** (never auto-merges into `main`) |
| **6. CI & Deploy** *(optional)* | `/selcy-deploy ci`, `/selcy-deploy` | **Direct in orchestrator** | Offered explicitly after PR merge; engineer confirms env/secrets before any deploy |

## The Fourteen Skills — Routing Contract

This suite contains **fourteen skills**. Excluding `selcy-orchestrator` itself and `/selcy-orchestrator-ops` (the human-invoked on-call recovery layer), the **twelve routable skills** under `software-engineer/` follow one absolute boundary: **human decisions stay interactive; code execution and verification delegate to isolated workers; never invent business rules or edit `context/` contracts to match buggy code.**

- **Interactive direct stages (human-gated):** `/selcy-brainstorm`, `/selcy-sdd`, `/selcy-audit`, `/selcy-sdd change`, `/selcy-grill`, `/selcy-deploy`.
- **Delegated isolated workers:** `/selcy-design` (or direct when Open Design MCP lives in host), `/selcy-implement`, `/selcy-debug` (contract bugs only, max 2 rounds), `/selcy-check`, `/selcy-test`, `/selcy-debt` (`record` only), `/selcy-sync`.

## Prerequisites Before First Code Delegation

1. **Approved `context/` bundle** passes `python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode bootstrap`.
2. **State initialized** via `python3 <skill-dir>/scripts/orch-state.py init "<project-dir>"` (plus Hermes kanban cards if using [references/hermes-kanban-backend.md](references/hermes-kanban-backend.md)).
3. **Delegation backend verified once:**
   - For CLI runners (`opencode`, `claude`, `agy`, `codex`, `gemini`): run live probe `python3 <skill-dir>/scripts/runner.py <runner> spawn --project-dir "<project-dir>" --title "<prefix>-probe-ready" --prompt "echo ready"` and confirm `--skill selcy-sync` resolves as a real skill (never plain text). See [references/runners.md](references/runners.md).
   - For native host subagents or Orca workers: verify subagent worktree access and confirm how distinct-model review will run (native model switch or `scripts/runner.py` fallback).
4. **Role models & cadence recorded** in `context/progress-tracker.md` (`## Models`: `runner:`, exact pinned `build:` ID, `review:` ≠ `build:`, `test:` — never prose placeholders like `host-assigned model`) and `context/ui-context.md` (`design cadence: upfront-all | per-feature` when UI features exist).
5. **Git repository initialized with seed commit:** `AGENTS.md`, `context/`, and `docs/prd.md` (if present) are committed in `git HEAD` (`chore: seed SELCy context bundle`) before `00-project-setup` or any worker runs (enforced mechanically by `verify-gate.py --mode bootstrap` and `--mode pre-build`; or degraded `--no-git` mode explicitly acknowledged by the engineer).

## Phase A: Bootstrap Orchestration (Once per Project)

Read and run **[references/phase-a-bootstrap.md](references/phase-a-bootstrap.md)** once after `context/` is approved (`A0` bootstrap gate + brownfield rule → `A1` `wave-plan.py`, `milestone-git.py start`, `orch-state.py init` + commit state, role models, concurrency limit, `design cadence`, LAN preview server + dev seed credentials → `A2` report ready state; in Hermes mode exit for the dispatcher, in universal mode proceed straight to Stage 2 / Phase B).

## Phase B: Stateless Worker Loop (Per Wave & Per Feature)

Persist every session ID, design approval, preview URL, and block reason to `context/.orchestrator-state.json` (and card comments when using Hermes Kanban) before ending any turn.

### B0. Audit Sessions, Compute Waves, and Enforce Design & Pre-Build Gates

1. Compute overlap-safe waves mechanically:
   ```bash
   python3 <skill-dir>/scripts/wave-plan.py "<project-dir>" --pending-only --concurrency <N> --milestone <slug>
   ```
2. **Session drift check:** inspect `context/.orchestrator-state.json` (and `opencode session list --format json` when using `opencode`) for `<prefix>-<NN>`: if a build session already exists for feature `<NN>`, **resume** it (`B1b`); never fork duplicate `-r2` sessions.
3. **Run mechanical pre-build gate:**
   ```bash
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode pre-build --feature <NN>
   ```
   - **Upfront-all cadence (`design cadence: upfront-all`):** `verify-gate.py` mechanically blocks **every** feature until **all** UI features (`needs_design: true`) have passing `design/XX-*.md` + `-ref.html` + `.png` (`check-design-artifact.py`) **and** explicit engineer approval (`orch-state.py approve-design --feature all`). Never jump to code before the engineer sees and approves all prototypes.
   - **Per-feature cadence (`design cadence: per-feature`):** load [references/design-and-scouts.md](references/design-and-scouts.md#design-runner-and-handoff-gates), check `design_session_id` in `context/.orchestrator-state.json` (never spawn a duplicate `selcy-designer` while one is already active — persist it via `orch-state.py update --feature <NN> --status designing --design-session-id <id>`, never inside free-text `--note`), run `@selcy-design <NN>`, verify with `check-design-artifact.py`, obtain explicit engineer approval (`orch-state.py approve-design --feature <NN>`), commit artifacts on `milestone/<slug>`, and re-run `pre-build`.
   - If `verify-gate.py` flags a `_stale:_` spec or missing `build:` model, block (`B4`) and ask the engineer.
4. For large read-only triage (failed logs, overlap checks, `context/` diff audits), use cheap read-only scouts per [references/design-and-scouts.md](references/design-and-scouts.md#read-only-scouts).

### B1. Fan-Out Isolated Worktrees & Delegate One Feature per Worker

Create one isolated worktree per parallel feature off `milestone/<slug>` ([references/scheduling-and-waves.md](references/scheduling-and-waves.md), [references/milestone-workflow.md](references/milestone-workflow.md)):

```bash
python3 <skill-dir>/scripts/milestone-git.py feature-worktree \
  --project-dir "<project-dir>" --milestone "<slug>" --feature "<NN>" --slug "<feat-slug>"
```

Delegate **pointer-only** inside `../wt-<NN>` using the configured adapter ([references/delegation-backends.md](references/delegation-backends.md)):
- **B1a — Create session (first run):** spawn worker with `--skill selcy-implement --args <NN> --title <prefix>-<NN>-<slug> --model <build-model>` (or equivalent native subagent / Orca worker prompt invoking `/selcy-implement <NN>` inside `../wt-<NN>`). Immediately persist `session_id` via `orch-state.py update "<project-dir>" --feature <NN> --status in_progress --session-id <id>`.
- **B1b — Resume interrupted or bug-fix session:** resume the **same** `session_id` (`runner.py <runner> resume --session <id> --skill selcy-implement --args <NN>`). If `/selcy-grill` + `/selcy-sync` updated any `context/` file while this worker was paused, commit those `context/` updates on `milestone/<slug>` and sync/rebase `milestone/<slug>` into `../wt-<NN>` **before** resuming so the worker reads the ratified contract.

### B2. Evaluate Output & Contract-Bug Debug Loop

Check **both** exit code and output text (reject 0-exit CLI usage dumps):
- **Owed decision** (written `context/` + spec are silent) → stop immediately and block (`B4`), forwarding the decision panel verbatim to the engineer.
- **Contract-defined bug** (code disagrees with written spec/standards) → resume the **same** build session with `@selcy-debug` (**max 2 rounds**; 3rd failure blocks via `B4`).
- **Clean build exit** → claim, not proof → proceed to `B3`.

### B3. Merge Gate, Progressive Validation Packet & Milestone Review

1. **Per-feature fan-in merge (milestone mode, recommended default):** run 0-token mechanical gates (`verify-gate.py --mode post-build --review-scope defer` + feature tests) and merge into `milestone/<slug>`:
   ```bash
   python3 <skill-dir>/scripts/milestone-git.py merge-feature \
     --project-dir "<project-dir>" --milestone "<slug>" \
     --feature "<NN>" --branch "feat/<NN>-<feat-slug>" --worktree "../wt-<NN>" --defer-review
   ```
   Merge conflicts abort cleanly and block immediately (`B4`). After each wave merges, reconcile tracker/state directly on `milestone/<slug>` (inline `@selcy-sync` check + `orch-state.py update --feature <NN> --status done` — never spawn a fresh `selcy-builder` subagent session solely to edit two post-merge lines in `context/progress-tracker.md`), and commit `context/.orchestrator-state.json` before the next `merge-feature`.
2. **Mandatory Progressive Validation Packet (after EVERY merged feature/wave):** per [references/delegation-backends.md](references/delegation-backends.md#3-mandatory-progressive-validation-packet-after-every-feature-or-wave), automatically deliver:
   - Progress map + test/gate counts,
   - Live preview URL verified with `scripts/orch-state.py probe-preview --url <url>` (and persisted right after the first passing probe via `scripts/orch-state.py update "<project-dir>" --preview-url "<url>"`),
   - Local dev login credentials (or explicit *"No login required yet"* — immediately refresh `preview.dev_credentials` via `scripts/orch-state.py update "<project-dir>" --dev-creds "<local dev login>"` once the auth feature lands so it never stays stale),
   - 2–4 plain-language *"What to look for and try"* steps with direct routes,
   - For UI features: `check-design-artifact.py --feature <NN> --verify-live-css <ui-src-dir>` parity result + side-by-side Prototype vs Live desktop (`1360x900`) and mobile (`390x844`) PNGs.
3. **Consolidated milestone gate (once before PR into `main`):**
   - **Distinct-model 4-lens + standing DoD review (`review:` ≠ `build:`):** delegate fresh session `@selcy-check review milestone <slug>` (production code + migrations first, stamping `Reviewer-Model:`, checking live render vs `-ref.html` frames on UI features). Under **Mode B (`cli-runner`)**, fan out one `runner.py` call per lens (`Standards`, `Spec`, `Security`, `Tests`) instead of one monolithic session so large milestone diffs never hit `rc=124` timeouts, then run a short aggregator/probe pass to verify `blocks-close` claims and write `context/.reviews/milestone-<slug>.md`. After fixing security `blocks-close` findings (auth, RBAC, IDOR, secrets, or injection), run a **targeted distinct-model reviewer re-pass** on the fix commit(s) before opening the PR rather than relying solely on self-verification and tests.
   - **Risk-triggered `@selcy-test`:** delegate fresh session on `<test-model>` only when builder tests miss a `testing-standards.md` critical invariant, the Tests lens flags a gap, or brownfield code changed.
   - **Deterministic security scan & triage:** run `security-scan.py --write-check-md docs/CHECK.md` before `milestone-git.py finish`. Any `ok: false` hit must be fixed (real secret or tracked `.env`) or explicitly triaged as a non-production doc/test fixture (`selcy-ignore-secret` inline marker or documented disposition in `docs/CHECK.md` / `context/debt.md`).
   - **Open milestone PR & STOP:** refresh stale `## Current Phase` / `## Current Goal` headers in `context/progress-tracker.md` to match the completed milestone (and commit), then run `scripts/milestone-git.py finish --project-dir "<project-dir>" --milestone "<slug>" --features <list> --base main --tag [--open-pr]`. Verify `missing_feature_tags` in the JSON output (create any missing `feat-<NN>` tag or note why it was omitted). Report the PR URL and stop for human merge; never auto-merge into `main`.
4. **Optional Stage 6 (after human merges PR):** ask once whether the engineer wants `/selcy-deploy ci` (GitHub Actions + CODEOWNERS) and/or `/selcy-deploy` (deployment preflight + `docs/DEPLOY.md`).

### B4. Block, Record Reason, and Route to Engineer

When an owed decision surfaces, a merge conflicts, 2 debug rounds fail, or any mechanical gate fails:
1. Record the block via `scripts/orch-state.py update "<project-dir>" --feature <NN> --status blocked --block-reason "<reason>"` (plus `kanban_block` in Hermes mode).
2. Report verbatim to the engineer: feature `<NN>`, block kind (`owed decision`, `failed`, `gate mismatch`, `review/test failure`), exact question or error, session ID, and the resolving skill (`/selcy-grill` + `/selcy-sync` for a missing rule — or `/selcy-sdd change` if modifying an existing implemented rule — followed by committing & syncing `context/` into `../wt-<NN>` before resuming; `/selcy-design <NN>`; `/selcy-debug`; or `/selcy-sdd specs <NN>`).

Stop the entire run if `context/progress-tracker.md` is missing/unreadable or 3 consecutive delegations fail before producing output.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "I'll skip `/selcy-design` or start coding `00` while UI prototypes wait so we move faster." | Under `design cadence: upfront-all`, `verify-gate.py` blocks all implementation until every UI prototype is generated and approved (`orch-state.py approve-design`). Silence is never approval. |
| "I'll summarize the spec in a prompt instead of delegating `/selcy-implement <NN>`." | Paraphrasing strips `/selcy-implement`'s mechanical input-coverage gate and lets builders invent rules unattended. Always delegate pointer-only. |
| "I'll review with the build model because switching models takes an extra step." | Same-model review shares the builder's blind spots and fails `verify-gate.py`'s `Reviewer-Model` gate. |
| "The `selcy-builder` subagent returned a transient 503, so I'll fall back to the host's built-in `general` subagent." | Generic host subagents bypass `selcy-builder` / `selcy-reviewer` permission guards (`*.env*` read denial, read-only review enforcement). Retry with bounded backoff or block via `B4` — never route role work to an unscoped generic subagent. |
| "The feature merged cleanly; I'll just say 'feature 01 done' without probing the preview server." | Engineers cannot validate progress from a blind line. Always probe the preview URL and send the full Progressive Validation Packet. |
| "The milestone PR is green, so I'll merge it into `main` and deploy automatically." | Merging to `main` and deploying to production are irreversible human boundaries. Always stop at the PR and ask before `/selcy-deploy`. |

## Red Flags

- Delegating `/selcy-implement` before `verify-gate.py --mode pre-build` passes or before engineer design approval is recorded.
- Reporting a preview URL without running `scripts/orch-state.py probe-preview`, or omitting dev login credentials and plain-language check steps.
- Assuming Hermes Kanban is present when `orch-state.py detect` reports `hermes_kanban_active: false`.
- Forking sibling `-r2` build sessions instead of resuming the single recorded `session_id`.
- Editing `context/` contracts to match buggy code instead of blocking on an owed decision.
- Running `00-project-setup` before `AGENTS.md` and `context/` are committed in git, or letting any build commit delete protected SELCy files (`AGENTS.md`, `context/`, `design/`, `docs/prd.md`).
- Running raw `cat` or unmasked dumps on client auth config files (e.g., `~/.claude/settings.json`, `~/.codex/auth.json`, token files) that leak API keys into session logs.

## Verification

Before closing any feature, wave, or milestone:

- [ ] `scripts/orch-state.py detect` and `init` established host, delegation backend, and `design cadence`.
- [ ] `scripts/verify-gate.py --mode pre-build` and `--mode post-build` exited `0` (with `--review-scope milestone` enforced at `milestone-git.py finish`).
- [ ] Every UI feature passed `check-design-artifact.py` (pre-build) and `--verify-live-css` token parity + side-by-side Prototype vs Live screenshots (post-build).
- [ ] Progressive Validation Packet delivered after each merged feature/wave with probed preview URL, dev credentials, and plain-language verification steps.
- [ ] Exact model IDs pinned in `## Models`, distinct-model review (`Reviewer-Model == review:` and `!= build:`), `0` unresolved `blocks-close` findings, and answered `## Definition of Done` verified before PR creation; `main` was never auto-merged.
- [ ] `security-scan.py` executed and triaged (zero unaddressed secrets/tracked `.env`) and `missing_feature_tags` checked in `milestone-git.py finish`.

## Portability

Runs identically on any Agent Skills client (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes) across Linux, macOS, and Windows with Python 3 and `git` (or explicitly acknowledged `--no-git` degraded mode). Default state lives in `context/.orchestrator-state.json` via `scripts/orch-state.py`; Hermes Kanban is an optional adapter ([references/hermes-kanban-backend.md](references/hermes-kanban-backend.md)).
