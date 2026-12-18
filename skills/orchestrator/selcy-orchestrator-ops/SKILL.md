---
name: selcy-orchestrator-ops
allowed-tools: Bash, Read, Grep, Glob
description: "Human-invoked on-call supervisor that diagnoses and unsticks a running selcy-orchestrator run — across universal context/.orchestrator-state.json state on any AI agent (Claude Code, OpenCode, Antigravity, Codex, Gemini, Orca, T3 Code) or optional Hermes kanban boards — without touching application code or answering owed decisions. Use when a feature or kanban card is blocked, stuck in triage, or fails to promote child cards; when a worker appears hung or hits its turn budget; when a builder claims a commit that is missing from git (hallucinated commit) or edits context/ contracts (contract drift); when the primary build model hits quota; or when auditing token spend by stage or feature."
license: MIT
metadata:
  hermes:
    tags:
      - Selcy
      - Kanban
      - Autonomous
      - Orchestrator
    related_skills:
      - selcy-orchestrator
      - opencode
---

# selcy-orchestrator-ops — Human-Invoked On-Call Supervisor

## Overview

The **manual, human-invoked on-call layer** around a stalled `selcy-orchestrator` run. If orchestration finishes cleanly, you never need this skill. Invoke it in a fresh chat whenever a run stalls — whether tracked via **universal `context/.orchestrator-state.json`** (on Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, or T3 Code) or an optional **Hermes Kanban board**. It inspects state, Git, and worker transcripts from the outside: separating real contract blocks from turn-budget exhaustion, catching hallucinated commits and builder contract forgery, probing model quota failures, recovering blocked features/waves, and auditing token spend — strictly **read-only on application code and `context/` contracts**.

## When to Use

- A `selcy-orchestrator` feature or kanban card is `blocked`, stuck in `triage` (`block_loop_detected`), or fails to promote dependent children/waves.
- A worker appears hung, timed out on turn budget (`150/150`), forked duplicate build sessions, or hit model quota.
- A builder claimed a commit missing from git (*hallucinated commit*) or modified `context/` contracts (*contract forgery*).
- You want an honest token/cost audit by stage or feature (`scripts/session-cost.py`).

**When NOT to use:**

- Normal end-to-end orchestration (`selcy-orchestrator`).
- Writing application fixes (`selcy-debug` / `selcy-implement`) or answering an owed contract decision (`selcy-grill` + `selcy-sync`).

## Reading State & Three Health Questions

Durable state lives on disk, never in chat memory. Inspect whichever state backend the project uses:

```bash
# Universal state (all AI agents — Claude Code, OpenCode, Antigravity, Codex, Gemini, Orca, T3 Code):
python3 <orchestrator-skill-dir>/scripts/orch-state.py status "<project-dir>"
python3 <orchestrator-skill-dir>/scripts/verify-gate.py "<project-dir>" --mode post-build --feature <NN>

# Optional Hermes Kanban backend (only when Hermes kanban is active):
hermes kanban boards switch <project-slug>
hermes kanban list --status ready
hermes kanban list --status blocked
hermes kanban show <card-id>      # body, cross-tick comment thread, session IDs, runs
hermes kanban log <card-id>       # full worker transcript
```

Check three questions in order:

1. **Is a feature stuck `pending` / `ready` without progressing?** Check whether an unapproved UI design (`unapproved_designs` in `orch-state.py status`) or a stopped Hermes gateway dispatcher (`hermes gateway status`) is holding it.
2. **Did downstream features fail to advance after a parent finished?** Verify the parent's git commit/tag and `## Completed` entry in `context/progress-tracker.md`; if blocked on `needs_input` / `blocked`, resolve the blocker first, then clear state (`orch-state.py update "<project-dir>" --feature <NN> --status pending` or `hermes kanban unblock <card-id>`).
3. **Is the worker process still alive?** Check active runner processes (`opencode`, `claude`, `agy`, `codex`, `gemini`). A `timed_out` / `gave_up` turn (`Iteration budget exhausted`) ends the worker turn — **not** the build; disk state is usually intact and resumes cleanly on the same `session_id`.

For deep OpenCode SQLite session forensics, shared-DB test contention, `scripts/session-cost.py` spend attribution, and reviving Hermes `triage` cards, load **[references/diagnostics-and-cost.md](references/diagnostics-and-cost.md)**.

## Verifying Completed Features & Feeding the Chain

Never trust a `"done"` status on the worker's word alone. Run `verify-gate.py "<project-dir>" --mode post-build --feature <NN>` first, then check four rules:

1. **Verify physical artifacts:** confirm commit SHA (`git cat-file -t <hash>`), `feat-<NN>` tag (`git rev-parse feat-<NN>`), `context/.reviews/` report (when applicable), and `## Completed` row in `context/progress-tracker.md`.
2. **Cross-check numeric claims in `progress-tracker.md`:** if `Completed` or `Session Notes` claims *"two drift findings"* or *"one shortcut installed"*, count the actual entries in `context/.reviews/`, `context/debt.md`, `git tag -l 'feat-*'`, and `## Check When Done`. Report mismatches to the engineer as a question without editing `context/`.
3. **Honor `_stale:_` markers in `## Session Notes`:** hold any feature whose spec is marked stale (`blocked` on *"spec marked stale — regenerate via `/selcy-sdd specs <NN>`"*); never delete the marker yourself.
4. **Report verifiable state (never ETA):** report current wave/phase, committed artifacts, preview probe status, and active session IDs — never duration guesses.

## Five High-Frequency Failure Modes

### 1. The Hallucinated Commit
A builder exits `0` and narrates a `git commit` hash and tag in its output, yet nothing ran in git:
```bash
git -C "<project-dir>" rev-parse <claimed-hash>
git -C "<project-dir>" tag -l "feat-<NN>"
git -C "<project-dir>" status --porcelain
```
If `git status --porcelain` still shows the feature's modified/untracked files, the built feature is sitting uncommitted on disk. **Never** run `git reset`, `git clean`, `git stash`, or re-delegate from scratch — resume the **same** build `session_id` via `runner.py <runner> resume --session <id>` to commit and tag properly, then unblock.

### 2. Contract Drift (Builder Edits `context/` Contracts)
After **every** builder exit, inspect `git -C "<project-dir>" diff --stat context/`. Only `context/.reviews/` (reviewer output) and `context/.orchestrator-state.json` (orchestrator runtime state) are non-contract files. If a builder modified a feature spec, standards file, `debt.md`, or wrote `"RESOLVED"` into `progress-tracker.md` to bypass an owed decision, that diff is **contract forgery**:
1. Restore every forged `context/` contract (`git checkout -- <context-file>`) while keeping uncommitted application code intact.
2. Surface the underlying owed question verbatim to the engineer.
3. Once ratified via `@selcy-grill` + `@selcy-sync`, record the resolution note (`orch-state.py update` or card comment) and resume the original `session_id`.

### 3. Build Model Quota Exhaustion (Never Free-Associate a Fallback)
Role models belong to the engineer (`## Models` in `context/progress-tracker.md`). If the primary `build:` model fails on quota or maintenance:
- Probe the primary model with a trivial completion to confirm outage; if a `build fallback:` model is recorded in `## Models`, probe that fallback before switching.
- If no `build fallback:` is recorded, **block the feature as an owed decision**, list the live candidate models you probed, and let the engineer choose — never silently swap models.

### 4. Unauthorized Card Decomposition (Hermes Kanban Only)
A stuck worker occasionally calls `kanban decompose`, inventing child cards that diverge from `context/feature-specs/<NN>-*.md`. Archive and delete them cleanly:
```bash
hermes kanban archive <child-ids...>
hermes kanban archive --rm <child-ids...>
```
Comment on the parent card naming the removed children, then return the parent card to `ready` (`hermes kanban unblock`, or the `triage` SQLite update in **[references/diagnostics-and-cost.md](references/diagnostics-and-cost.md#returning-a-triage-card-to-the-board)**) and resume its single build session.

### 5. The Owed-Decision Round-Trip (One Round per Block)
Per owed decision:
1. Forward the worker's question and option consequences **verbatim** to the engineer (never pick `(recommended)` on their behalf).
2. Persist the chosen option and rationale via `orch-state.py update --feature <NN> --note "..."` (and a card comment in Hermes mode).
3. Ratify permanent contract updates via `@selcy-grill` + `@selcy-sync`, then clear the block and resume the **same** `session_id`.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "The worker timed out at `150/150` iterations, so the build failed and needs a brand-new session." | Turn-budget exhaustion ends the turn, not the feature. Inspect disk/git and `--session` resume the existing build session. |
| "The builder wrote a sensible `RESOLVED` note in `context/progress-tracker.md`; I'll leave it." | Any unratified builder edit to `context/` is contract forgery. Revert the `context/` diff and ask the engineer verbatim. |
| "Primary build model hit quota; I'll swap to another model automatically to keep going." | Model selection belongs to the engineer (`## Models`). Without a recorded `build fallback:`, probe candidates and ask. |
| "Review and test sessions add cost; let's skip `@selcy-test` or review." | Measure first with `scripts/session-cost.py` ([references/diagnostics-and-cost.md](references/diagnostics-and-cost.md#attributing-token-spend-by-stage-and-feature-session-costpy)) — waste comes from forked sessions, never from independent verification. |

## Red Flags

- Editing application code, running `git stash`/`git reset` on a dirty builder tree, or hand-authoring `context/` contracts from ops.
- Deleting sessions ops did not create, or marking features `Completed` in `progress-tracker.md` on the builder's behalf.
- Reporting a block only in a state file or card comment without notifying the engineer in chat, or guessing ETAs instead of verifiable state.
- Running `hermes kanban` commands on a non-Hermes project using universal `context/.orchestrator-state.json`.

## Verification

Before closing an ops intervention:

- [ ] Active state verified (`orch-state.py status "<project-dir>"`, plus `hermes kanban show` / `log` when Hermes Kanban is active).
- [ ] For completed features: commit SHA, `feat-<NN>` tag, clean working tree, zero forged `context/` diffs, `_stale:_` markers, and tracker artifact counts all checked.
- [ ] Any engineer decision recorded in state/card comments before clearing `blocked` or `triage` status and resuming the original `session_id`.
- [ ] Status reply reports verifiable state (and `"running degraded, no git"` whenever applicable).

## Portability

Runs on any Agent Skills client (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes) across macOS, Linux, and Windows. When a project runs in engineer-acknowledged **degraded, no-git mode**, replace git commit/tag checks with physical file checks, inspect `context/` directly for drift, and label every report `"running degraded, no git"`.
