---
name: selcy-orchestrator
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent
description: "Automates the per-feature SELCy build loop unattended: bootstraps a DAG of kanban cards from context/progress-tracker.md, delegates each feature to opencode run (@selcy-implement, independent @selcy-check review, independent @selcy-test), resumes interrupted build sessions, runs up to two @selcy-debug fix rounds on contract-defined bugs, and blocks on owed decisions. Use after approving a /selcy-sdd, /selcy-audit, or /selcy-sdd change bundle when you want autonomous execution."
---

# selcy-orchestrator — Autonomous Feature-Loop Runner

## Overview

The automation manager above the SELCy skill suite. Once a `context/` bundle exists and the engineer approves the plan, this skill turns remaining features into a dependency-ordered kanban board (or hybrid wave loop) and drives each feature through design, build, independent review, independent testing, and mechanical verification — stopping immediately whenever the written contract cannot answer a question.

## When to Use

- After `/selcy-sdd`, `/selcy-audit`, or `/selcy-sdd change` produces an approved `context/` bundle and you want unattended multi-feature execution (**Phase A: Bootstrap**).
- Automatically when the Hermes gateway dispatcher spawns a worker tick for a `ready` feature card (**Phase B: Worker Loop**).

**When NOT to use:**

- You want to inspect and steer every feature manually between chats (run `/selcy-implement NN` per chat instead).
- You need to diagnose or unstick a stalled board from the outside (use `/selcy-orchestrator-ops`).
- You want to rewrite specs or settle open design choices (use `/selcy-sdd change` or `/selcy-grill`).

## Session Contract & Stateless Worker Rules

Every `opencode run` is titled with the project's **session prefix** (derived once from the project directory basename — e.g. `inventory`, `weather-dashboard` — and recorded in `context/progress-tracker.md` and the first card; never mix two prefixes in one project):

| Stage | Session Title (`<prefix>` = project slug) | Resumed? | Why |
| --- | --- | --- | --- |
| **Build** | `<prefix>-<NN>-<slug>` | **Yes (`--session`)** | Preserves accumulated bundle reading and partial progress across crashes or debug rounds. Never fork `-r1` / `-build2` siblings. |
| **Review** | `<prefix>-milestone-<slug>-review` (default in milestone mode) or `<prefix>-<NN>-<slug>-review` / `<prefix>-w<N>-review` | **No, always new** | Fresh session on a **different model** than `build:` so the reviewer never inherits builder rationalizations. |
| **Test** | `<prefix>-milestone-<slug>-test` or `<prefix>-<NN>-<slug>-test` | **No, always new** | Separate session on `<test-model>` writing tests from `testing-standards.md` and the spec rather than builder assumptions. |
| **Verify** | `<prefix>-<NN>-<slug>-verify` | **No, on-demand** | Spawned only when desk verification leaves a `Check When Done` item unproven; record its session ID on the card. |

**The worker has zero memory between dispatcher ticks.** Persist everything the next tick needs before your turn ends:
- **Build session ID** → card comment + card metadata, written **immediately when `opencode run` starts** (before waiting for completion).
- **Build-harness skill prefix (`@` or `/`) & project session prefix** → card comment, card metadata, and `context/progress-tracker.md` (detected once per project, reused everywhere).
- **Role models (`build:`, `review:`, `test:`) & concurrency limit** → `## Models` in `context/progress-tracker.md` + first card.
- **Block reasons, resume commands, and completion reports** → written **both** to the card and to the incoming chat gateway reply (`Telegram`, `Discord`, or active chat) so the engineer is notified immediately.
- If a prior chat rule is missing from this skill, the card, and `context/`, report that you do not have it rather than guessing.

## Prerequisites (All Six Must Hold Before Delegating)

1. **`context/` bundle exists** (from `/selcy-sdd`, `/selcy-audit`, or `/selcy-sdd change`). *Single bootstrap exception:* when `context/` is absent at Phase A0, relay `/selcy-sdd` once verbatim (see [references/phase-a-bootstrap.md](references/phase-a-bootstrap.md)).
2. **`context/progress-tracker.md` passes mechanical bootstrap check** and names a valid `Current Goal` in `context/feature-specs/`:
   ```bash
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode bootstrap
   ```
3. **A supported agent runner is on `PATH`** and executable in `<project-dir>`: `opencode`, `claude` (Claude Code), `codex` (Codex CLI), `agy` (Antigravity CLI), or `gemini` (Gemini CLI). Record the choice as `runner:` in `## Models`. Every delegation goes through `scripts/runner.py <runner> spawn|resume` ([references/runners.md](references/runners.md)); the `opencode run` lines in this file are what the `opencode` adapter expands to.
4. **Kanban toolset enabled** on the active Hermes profile (`hermes tools enable kanban`) for autopilot mode — whichever profile runs this skill *is* the worker. Without kanban tools, run **Hybrid mode** ([references/scheduling-and-waves.md](references/scheduling-and-waves.md)).
5. **Live delegation probe passes once before the first build** (never substitute `--help`):
   ```bash
   python3 <skill-dir>/scripts/runner.py <runner> spawn --project-dir "<project-dir>" --title "<prefix>-probe-ready" --prompt "echo ready"
   ```
   Stop on non-zero exit or if stdout prints usage / `Unrecognized flag` / error text. Then confirm once that the runner resolves a skill invocation (`--skill selcy-sync`, read-only) instead of treating it as plain text. (opencode equivalent: `cd "<project-dir>" && opencode run --title "<prefix>-probe-ready" --auto "echo ready"`.)
6. **Git repository exists, or degraded no-git mode is explicitly acknowledged:** if `<project-dir>` is not a git repo, ask the engineer whether to run `git init` now or proceed degraded (`--no-git` on `verify-gate.py`, whole-file review, mtime test window, disk-only artifact checks, labeled `"running degraded, no git"` in every report).

## The Fourteen Skills — Routing Contract

This suite contains **fourteen skills**. Two sit outside worker routing altogether: `/selcy-brainstorm` (runs before any project directory or bundle exists) and `/selcy-orchestrator-ops` (the human-driven on-call layer around a stalled board). For the **twelve routable skills**, the manager rule is absolute: **execute against written contracts; never author or rewrite contracts.**

| Skill | Orchestrator Action | Contract Boundary |
| --- | --- | --- |
| `/selcy-sdd` | **Names only** *(1 gated A0 bootstrap relay)* | Choosing what to build is the engineer's decision. |
| `/selcy-audit` | **Names only** | Full brownfield bundle creation — reserve for unfamiliar or multi-milestone (`> 5` features) repos that lack enduring standards. |
| `/selcy-sdd change` | **Names only** | Default brownfield entry for scoped changes (`<= 5` CRs) on an existing tested repo (blast-radius mode — skip full `/selcy-audit` first); its change specs build like any feature. |
| `/selcy-design` | **Delegates before builder** *(names `full`)* | Required stage whenever a spec has `## Design Reference` and lacks `design/NN-*.md` + tracker `## Design` line. `/selcy-design full` batch trade-off is named only, never imposed. |
| `/selcy-implement` | **Delegates** | Runs `<prefix><NN>` build session with the mechanical input-coverage gate. |
| `/selcy-check` | **Delegates** | Runs `review` on every feature/wave (different model); runs `verify` on demand when an item is unproven. |
| `/selcy-test` | **Delegates** | Runs `<NN>` in a fresh session on `<test-model>`, scoping from the feature's committed tag/range. |
| `/selcy-debug` | **Delegates on contract-defined bugs** | Resumes the build session when code disagrees with a written contract (max 2 rounds; 3rd blocks). |
| `/selcy-grill` | **Names only** | Settling an owed decision belongs strictly to the engineer. |
| `/selcy-debt` | **Delegates (`record` only)** | Records pre-existing out-of-scope bugs/gotchas in `context/debt.md`; blocks only if on critical path. |
| `/selcy-sync` | **Delegates after each wave** | Reconciles tracker and reports drift; if stale specs appear, names `/selcy-sdd specs <NN>`. |
| `/selcy-deploy` | **Names only** | Deployment preflight, secrets, and client handoff sit at the owner boundary. |

## Phase A: Bootstrap the Board (Human-Invoked Once)

When invoked interactively in chat to set up orchestration for a project, read and execute **[references/phase-a-bootstrap.md](references/phase-a-bootstrap.md)** end to end (`A0` gate check → `A1` DAG card creation, concurrency & `## Models` prompts, LAN preview server + dev seed credentials → `A2` inert-mechanism disclosure, then exit without working cards).

## Phase B: The Worker Loop (Dispatcher-Spawned per Ready Card)

The gateway dispatcher spawns Phase B with `HERMES_KANBAN_TASK` and `HERMES_KANBAN_WORKSPACE`. Follow `B0` → `B4` strictly.

### B0. Read Card, Audit Sessions, and Run Pre-Build Gate

1. Call `kanban_show()` to read card title (`Build <NN>: ...`), body, parent handoffs, and comment thread.
2. **Session drift check:** inspect both the card comments and `opencode session list --format json` (in `<project-dir>`) for `<prefix>-<NN>`:
   - Card has session ID → **resume** (`B1b`).
   - Card has no ID, one matching `<prefix>-<NN>` session exists → adopt it, write it to the card, and **resume** (`B1b`).
   - Multiple matching build sessions exist → adopt the most recent, list all duplicates in your report (never delete them), and **resume** (`B1b`).
   - None exist → create once (`B1a`).
3. **Run mechanical pre-build gate:**
   ```bash
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode pre-build --feature <NN>
   ```
   - If `verify-gate.py` reports missing design artifacts on a `## Design Reference` spec, load **[references/design-and-scouts.md](references/design-and-scouts.md#design-runner-and-handoff-gates)**, run `@selcy-design <NN>` first, enforce the prototype approval hand-back gate, and re-run `pre-build` before spawning the builder.
   - If `verify-gate.py` flags a `_stale:_` spec marker or missing `build:` model in `## Models`, block (`B4`) and ask the engineer.
4. For large read-only tasks (failed transcript triage, session forensics, wave-overlap checks, `context/` diff checks), use cheap read-only scouts per **[references/design-and-scouts.md](references/design-and-scouts.md#read-only-scouts)**.

### B1. Delegate One Feature to `opencode run`

Detect the build harness skill prefix (`@` vs `/`) once per project (from engineer input or `opencode.jsonc` / target harness docs — never assume the prefix used to invoke `selcy-orchestrator` in Hermes matches `opencode run`). Record it in the card and `context/progress-tracker.md`; if unknown, ask and block.

**Runner:** the commands below are the `opencode` adapter's expansion. For any runner, call `scripts/runner.py <runner> spawn --project-dir <dir> --skill selcy-implement --args <NN> --title <prefix>-<NN>-<slug> --model <build-model>` (or `resume --session <id>`). It renders the skill prefix (`@`, `/`, `$`) itself, refuses to paraphrase the spec, and returns one JSON object; record its `session_id` on the card immediately. Where `session_id_source` is null (`agy`, `codex` without a thread event), treat the session as unrecoverable and rebuild from the card comments and `git` state instead of guessing an id.

- **B1a — First delegation (create session):**
  ```bash
  cd "<project-dir>" && opencode run --title "<prefix>-<NN>-<slug>" --model <build-model> --auto "@selcy-implement <NN>"
  ```
  *(When building in parallel alongside wave siblings, isolate in `../wt-<NN>` on branch `feat/<NN>` per **[references/scheduling-and-waves.md](references/scheduling-and-waves.md)**.)*
  **Immediately** record the printed `ses_<id>` via `kanban_comment(text="build session: ses_<id> — <prefix>-<NN>-<slug>")` and card metadata before waiting.
- **B1b — Resume interrupted or bug-fix session:**
  ```bash
  cd "<project-dir>" && opencode run --session ses_<id> --auto "@selcy-implement <NN>"
  ```

**Execution rules:** pass **only** the skill invocation and `<NN>` (never paraphrase the spec); pin `<project-dir>` via `cd`; call `kanban_heartbeat(note="delegated <NN> to opencode run, waiting")` at least hourly; wait synchronously until `opencode run` exits (never background and end the turn); and if a push fails on 403 while an engineer-approved push credential exists, use that credential rather than blocking.

### B2 & B2b. Read Result and Run the Bug-Fix Loop

Check **both** exit code and output text:
- **Exit 0, but stdout is CLI usage / `Unrecognized flag` / parse error:** delegation never ran. Fix the CLI invocation, re-probe once, and re-delegate — never treat a 0-exit usage dump as a completed build.
- **Exit non-zero (or build halted):** test one question — **does the written contract (`context/` + spec) already define what correct behavior is?**
  - **No (bundle is silent):** **Owed decision** → go straight to `B4` and block.
  - **Yes (code disagrees with written spec/standard/schema):** **Bug** → resume the **same** build session on `@selcy-debug`, up to **2 fix rounds** per feature (3rd failure blocks via `B4`):
    ```bash
    cd "<project-dir>" && opencode run --session <build-session-id> --auto "@selcy-debug"
    ```
    After each round, re-run the failing check and report in chat: what broke, which contract defined correct, what changed, and what re-ran green.
- **Exit 0 with builder completion report:** claim, not proof → proceed to `B3`.

### B3. Independent Review, Risk-Triggered Test, and Six-Point Verification

**Review & test cadence (M8 optimization):** in **milestone mode** (recommended default for multi-feature runs), merge each feature into `milestone/<slug>` with fast 0-token mechanical gates (`milestone-git.py merge-feature --defer-review`, which enforces clean tree, tracker `Completed`, `feat-<NN>` tag, zero forged `context/` diffs, and passing builder tests), then run **one** distinct-model 4-lens + standing DoD `@selcy-check review milestone <slug>` (scoped to production code + migrations first: `':!test/**' ':!context/**'`, stamping `Reviewer-Model:` so `verify-gate.py` rejects same-model self-reviews) and `security-scan.py` before `milestone-git.py finish`. Run a separate cold-context `@selcy-test` session only when **risk-triggered** (builder tests miss a `testing-standards.md` critical invariant, brownfield `/selcy-audit` or `/selcy-sdd change` touched legacy code, or the Tests lens requests extra regression coverage) — avoiding redundant cold-context test-only sessions that double token cost without increasing mutation kill rate. In **single-feature or trunk mode**, run `B3a` + `B3b` per feature with `--review-scope feature`.

1. **B3a — Review (new session, `<review-model>` != `<build-model>`):** read `review:` and `test:` from `## Models` in `context/progress-tracker.md` (if blank, ask once and block — never fall back to `<build-model>` silently).
   ```bash
   # Milestone mode (recommended default, once before milestone-git.py finish):
   cd "<project-dir>" && opencode run --title "<prefix>-milestone-<slug>-review" --model <review-model> --auto "@selcy-check review milestone <slug>"

   # Single-feature / trunk mode:
   cd "<project-dir>" && opencode run --title "<prefix>-<NN>-<slug>-review" --model <review-model> --auto "@selcy-check review <NN>"
   ```
   *(For multi-feature parallel waves in trunk mode, run one wave-batched `<prefix>-w<N>-review` after wave builds + tests drain; see [references/scheduling-and-waves.md](references/scheduling-and-waves.md).)* Record the review session ID on the card.
2. **B3b — Test (risk-triggered in milestone mode; new session on `<test-model>`):**
   ```bash
   cd "<project-dir>" && opencode run --title "<prefix>-<NN>-<slug>-test" --model <test-model> --auto "@selcy-test <NN>"
   ```
   *(In milestone mode, skip an unconditional cold `@selcy-test` pass when builder tests already pass `npm test` and cover all `testing-standards.md` critical invariants — let the Tests lens in `B3a` audit test quality and trigger `@selcy-test` only on uncovered critical invariants or brownfield changes.)* Record the test session ID on the card whenever run. Neither reviewer nor tester may edit implementation code.
3. **B3c — Mechanical + Six-Source Judgment:** run:
   ```bash
   # Per-feature merge in milestone mode (0-token mechanical gate; DoD enforced at finish):
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode post-build --feature <NN> --review-scope defer

   # Milestone finish or per-feature trunk mode:
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode post-build --feature <NN> --review-scope milestone --milestone <slug>
   ```
   Then verify all six sources agree:
   1. Every item in the spec's `## Check When Done` is proven (if any item was merely claimed without proof, delegate `opencode run --title "<prefix>-<NN>-<slug>-verify" --model <review-model> --auto "@selcy-check verify <NN>"`).
   2. Builder output addressed every item.
   3. `context/.reviews/milestone-<slug>.md` (or `<NN>*.md` in per-feature mode) has zero `blocks close` findings (also scan prior `.reviews/` for recurring finding classes across 2+ features/milestones; report recurring patterns and name `@selcy-grill` without editing `context/`).
   4. `@selcy-test` suite is green.
   5. `verify-gate.py` confirmed feature `<NN>` is under `## Completed` in `context/progress-tracker.md`, working tree is clean, commit/tag exist, and no `context/` contract was forged.
   6. When `-ref.html` exists, `docs/CHECK.md` carries the design compliance note (documented deviations go into completion metadata; a missing note blocks via `B4`).

   **All green → close as a guided tour:** call `kanban_complete(summary=..., metadata=...)` **and** reply on the incoming chat gateway with: (1) preview URL + dev login credentials, (2) routes touched, (3) one *"what you should see"* sentence grounded in `Check When Done`, (4) session IDs + whether proof was browser-verified (`@selcy-check verify` screenshots) or a desk check, and (5) any conservative session-cleanup candidates ([references/design-and-scouts.md](references/design-and-scouts.md#session-hygiene-and-cleanup)). Report **current state**, never duration/ETA estimates.

### B4. Block, Name the Resolving Skill, and Notify

When an owed decision surfaces, 2 bug-fix rounds fail, or `B3c` fails, call `kanban_block(reason="...")` **and** send the full block report to the engineer's chat gateway verbatim:

| Block Kind | Trigger | Skill Named to Resolve It |
| --- | --- | --- |
| **Owed decision** | Builder hit an ungrounded value or unapproved `opencode run` design prototype | `@selcy-grill` then `@selcy-sync` (never answer in chat alone) |
| **Failed** | Build or environment errored past bug-fix cap | `@selcy-debug` in build session (or `@selcy-grill` if contract gap) |
| **Gate mismatch** | Unaddressed `Check When Done` item, missing `design/NN-*.md` prototype, missing `docs/CHECK.md`, hallucinated commit, or forged `context/` diff | `@selcy-design <NN>` (missing prototype) or `@selcy-sdd specs <NN>` |
| **Review or test failure** | Unresolved `blocks close` review finding or red test after 2 fix rounds | `@selcy-debug` / `@selcy-implement` in build session (or `@selcy-grill` + `@selcy-sync` if standard is wrong) |

Include the feature number, block kind, verbatim question/error, relevant session IDs, and exact resume command (`hermes kanban unblock <card-id>`).

**Stop the entire run** (not just one card) if `context/progress-tracker.md` is missing/unreadable, `Current Goal` points to a non-existent spec, or 3 consecutive cards fail at delegation before producing output.

## Scheduling

Features and atomic issues (`04a-*`, `04b-*`, `04c-*`) form a DAG scheduled in waves with git worktree fan-out (`../wt-<NN>`) and `--no-ff` fan-in merges. Compute overlap-safe parallel waves mechanically before spawning workers with `python3 <skill-dir>/scripts/wave-plan.py "<project-dir>" --pending-only --concurrency 2`, then read **[references/scheduling-and-waves.md](references/scheduling-and-waves.md)** for parallel worktree/subagent waves and **[references/milestone-workflow.md](references/milestone-workflow.md)** (`scripts/milestone-git.py`) for milestone branches (`milestone/<slug>`) stopping at one human-reviewed PR into `main`.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "In hybrid mode I'll just pass a detailed spec summary prompt to `opencode run` instead of `@selcy-implement <NN>`." | A hand-written prompt bypasses `@selcy-implement`'s mechanical input-coverage gate, letting the builder invent money or auth rules unattended. Always invoke the real skill. |
| "The build crashed, so I'll start a fresh `--title feat-04-r2` session to be clean." | Forking sibling build sessions throws away context and fractures the audit trail. Always `--session <id>` resume the single build session per feature. |
| "The builder's option (a) is marked `(recommended)`, so I'll approve it to keep the overnight run moving." | Picking a recommended option on an owed decision authors contract without the engineer. Block and forward the panel verbatim. |
| "`review:` model isn't set yet, so I'll review with the build model for now." | Same-model review shares the builder's blind spots. Block and ask the engineer to populate `## Models`. |
| "This small bug requires editing `context/feature-specs/04-*.md` to match what the code actually does." | `context/` files are contracts; editing them to match code is contract forgery. Only small non-app infra/test/doc scaffolding outside `context/` may ever be repaired inline (and must be disclosed in chat). |

## Red Flags

- Spawning any `opencode run` without `--title` (or resuming via `--title` instead of `--session`).
- Spawning `@selcy-implement` on a `## Design Reference` spec before `verify-gate.py --mode pre-build` passes.
- Giving the engineer a time/ETA estimate instead of reporting verifiable build state.
- Closing a card silently on the board without replying on the chat channel, or trusting builder exit `0` without running `verify-gate.py --mode post-build`.
- Auto-merging a milestone integration branch (`milestone/<slug>`) into `main` without human PR review.
- Deleting any `opencode` session without explicit engineer approval.

## Verification

Before calling `kanban_complete` on feature `<NN>` (or closing a milestone):

- [ ] `verify-gate.py "<project-dir>" --mode post-build --feature <NN>` exits `0` (`--review-scope defer` allowed for intermediate milestone merges only; `milestone-git.py finish` enforces `--review-scope milestone` with every `## Definition of Done` item answered before the PR opens).
- [ ] Single build session ID, distinct-model review session ID (per-milestone or per-feature), and distinct-model test session ID are all recorded on the card.
- [ ] `context/.reviews/milestone-<slug>.md` (or `<NN>*.md`) shows zero `blocks close` items and `@selcy-test` exited green.
- [ ] Completion reply sent on the active chat gateway with preview URL, dev credentials, touched routes, *"what you should see"* check, and proof depth.

## Portability

Runs on any Agent Skills client across Linux, macOS, and Windows with a supported runner (`opencode`, `claude`, `agy`, `codex`, or `gemini`), Python 3, and `git` (or acknowledged `--no-git` degraded mode). Kanban autopilot uses Hermes (`hermes tools enable kanban`); clients without kanban run the identical delegation and `verify-gate.py` contract in Hybrid mode ([references/scheduling-and-waves.md](references/scheduling-and-waves.md)).
