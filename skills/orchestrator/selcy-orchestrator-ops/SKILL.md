---
name: selcy-orchestrator-ops
allowed-tools: Bash, Read, Grep, Glob
description: "Diagnoses and unsticks a running selcy-orchestrator kanban board without touching application code or answering owed decisions. Use when a feature card is blocked, stuck in triage, or fails to promote child cards; when a worker appears hung or hits its turn budget; when a builder claims a commit that is missing from git (hallucinated commit) or edits context/ contracts (contract drift); when the primary build model hits quota; or when auditing token spend by stage or feature."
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

# selcy-orchestrator-ops — On-Call Layer for Orchestrated Boards

## Overview

The human-facing supervisor around a running `selcy-orchestrator` board. While `selcy-orchestrator` works one card per tick, this skill inspects the board and worker transcripts from the outside: separating real contract blocks from turn-budget exhaustion, catching hallucinated commits and builder contract forgery, probing model quota failures, feeding unpromoted child chains, and routing owed decisions verbatim to the engineer without ever editing application code or `context/` contracts.

## When to Use

- A `selcy-orchestrator` card is `blocked` or in `triage` (`block_loop_detected`) and you need to determine whether the block is an owed decision, a bug, or a turn-budget timeout (`150/150`).
- A feature card reached `done` and you need to verify its real git/artifact state before promoting dependent child cards.
- A worker appears hung, forked duplicate build sessions, decomposed a card without authorization, hit model quota, or needs token-cost attribution (`scripts/session-cost.py`).

**When NOT to use:**

- Bootstrapping a new kanban board or running the worker tick itself (`selcy-orchestrator`).
- Writing application fixes (`selcy-debug` / `selcy-implement`) or answering an owed contract decision (`selcy-grill` + `selcy-sync`).

## Reading the Board & Three Health Questions

Durable state lives on the per-project board and in `context/progress-tracker.md`, never in chat memory:

```bash
hermes kanban boards switch <project-slug>
hermes kanban list --status ready
hermes kanban list --status blocked
hermes kanban show <card-id>      # body, cross-tick comment thread, session IDs, runs
hermes kanban log <card-id>       # full worker transcript
```

Check three questions in order:

1. **Anything `ready` for >2 minutes without turning `running`?** Gateway dispatcher is not spawning ticks (check `hermes gateway status`), not a card defect.
2. **Did child cards fail to promote after a parent reached `done`?** Dependency edges (`kind=dependency`) auto-promote when all parents finish; `needs_input` blocks require `hermes kanban unblock <card-id>` once the block is resolved.
3. **Is the worker process alive?** Check `ps -eo pid,cmd | grep "opencode run"`. A `gave_up` / `timed_out` entry reading `Iteration budget exhausted (150/150)` means the worker turn ended — **not** that the build failed; work on disk is usually intact and resumes on the next tick.

For deep SQLite session forensics, shared-DB test contention, `scripts/session-cost.py` spend attribution, and reviving `triage` cards, load **[references/diagnostics-and-cost.md](references/diagnostics-and-cost.md)**.

## Feeding the Chain After a Card Completes

Never trust a `done` card on the worker's word alone. Run the orchestrator's mechanical verifier first (`python3 <orchestrator-skill-dir>/scripts/verify-gate.py "<project-dir>" --mode post-build --feature <NN>`), then check four rules:

1. **Verify physical artifacts:** confirm commit SHA (`git cat-file -t <hash>`), `feat-<NN>` tag (`git rev-parse feat-<NN>`), `context/.reviews/<feature>.md`, and `Completed` row in `context/progress-tracker.md`.
2. **Cross-check numeric claims in `progress-tracker.md`:** if `Completed` or `Session Notes` claims *"two drift findings"* or *"one shortcut installed"*, count the actual entries in `context/.reviews/<feature>.md`, `context/debt.md`, `git tag -l 'feat-*'`, and `## Check When Done`. Report any count mismatch to the engineer as a question (never edit `context/` yourself; an agreeing count confirms, a mismatch routes to the engineer).
3. **Honor `_stale:_` markers in `## Session Notes`:** `/selcy-grill` writes `_stale:_` lines when a standards decision invalidates downstream specs. Hold any card whose feature spec is marked stale (`blocked` on *"spec marked stale — regenerate via `/selcy-sdd specs <NN>`"*); never let a builder implement a known-stale spec and never delete the marker yourself.
4. **Unblock ready children & report state (never ETA):** unblock child cards whose dependencies are all verified, and report current phase, committed artifacts, and active sessions — never time estimates.

## Five High-Frequency Failure Modes

### 1. The Hallucinated Commit
A builder exits `0` and narrates a `git commit` hash and tag in its transcript, yet nothing ran in git:
```bash
git -C "<project-dir>" rev-parse <claimed-hash>
git -C "<project-dir>" tag -l "feat-<NN>"
git -C "<project-dir>" status --porcelain
```
If `git status --porcelain` still shows the feature's modified/untracked files, the feature sits uncommitted in the working tree. **Never** run `git reset`, `git clean`, `git stash`, or re-delegate from scratch — that diff *is* the built feature. Resume the **same** build session (`opencode run --session <id>`) to commit and tag properly, attach verification output to the card, and unblock.

### 2. Contract Drift (Builder Edits `context/` Contracts)
After **every** builder exit, inspect `git -C "<project-dir>" diff --stat context/`. Only `context/.reviews/<feature>.md` is legitimate reviewer output. If a builder modified a feature spec, standards file, `debt.md`, or wrote `"engineer decision"` / `"RESOLVED"` into `progress-tracker.md` to bypass an owed decision, that diff is **contract forgery**:
1. Restore every touched `context/` contract (`git checkout -- <context-file>`) while leaving uncommitted application code intact.
2. Surface the underlying owed question verbatim to the engineer.
3. Once the engineer ratifies the answer (via `@selcy-grill` + `@selcy-sync`), record it in a card comment and resume the original build session.

### 3. Build Model Quota Exhaustion (Never Free-Associate a Fallback)
Role models belong to the engineer (`## Models` in `context/progress-tracker.md` and `context/ai-workflow-rules.md`; verify live flags via `ps -eo pid,cmd | grep "opencode run"`). If the primary `build:` model fails on quota or maintenance:
- Probe the primary model with a trivial completion to confirm whether it is truly down; if a `build fallback:` model is recorded in `## Models`, probe that fallback the same way before switching.
- If the primary is dead and **no** `build fallback:` is recorded, **block the card as an owed decision**, list the live candidate models you probed, and let the engineer choose — never silently swap in a free-tier or harness-default model.

### 4. Unauthorized Card Decomposition
A stuck worker occasionally calls `kanban decompose`, creating invented child cards that diverge from `context/feature-specs/<NN>-*.md`. Clean them up in two steps (delete requires archived state first):
```bash
hermes kanban archive <child-ids...>
hermes kanban archive --rm <child-ids...>
```
Comment on the parent card naming the removed children and why, then return the parent card to `ready` (`hermes kanban unblock` if `blocked`, or the `triage` SQLite update in **[references/diagnostics-and-cost.md](references/diagnostics-and-cost.md#returning-a-triage-card-to-the-board)**) and resume its single build session.

### 5. The Owed-Decision Round-Trip (One Round per Block)
A complex card can raise multiple sequential owed decisions across turns; an earlier answer never covers a new question. Per round:
1. Forward the card's question and option consequences **verbatim** in chat (never paraphrase spec nuances, and never pick `(recommended)` on the engineer's behalf).
2. When the engineer answers, write the chosen option, rationale, and affected downstream features into a **card comment immediately** so stateless future ticks see it.
3. Have the engineer ratify permanent contract updates via `@selcy-grill` and check drift via `@selcy-sync` (never tell the unattended worker to run `@selcy-grill`, and never hand-edit `context/` on your own assumption).
4. Return the card to `ready` (`unblock` or `triage` recovery) so the worker resumes the **same** `ses_<id>`.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "The worker timed out at `150/150` iterations, so the feature build failed and needs a new session." | Turn-budget exhaustion ends the worker turn, not the feature. Check disk/git and let the next tick `--session` resume the existing build session. |
| "The builder already wrote a sensible `RESOLVED` note in `context/progress-tracker.md`; I'll keep it." | Any unratified builder edit to `context/` is contract forgery. Revert the `context/` diff and ask the engineer verbatim. |
| "Primary build model hit quota, so I'll switch the session to a fast fallback model automatically." | Model selection is an engineer decision recorded in `## Models`. Without a pre-approved `build fallback:`, probe candidates and block for the engineer's pick. |
| "Review and test sessions are slowing the board down; let's drop `@selcy-test` to save tokens." | Run `scripts/session-cost.py` first ([references/diagnostics-and-cost.md](references/diagnostics-and-cost.md#attributing-token-spend-by-stage-and-feature-session-costpy)) — waste comes from forked build sessions, and cost never justifies skipping independent verification. |

## Red Flags

- Editing application code, stashing/cleaning a dirty builder working tree, or hand-authoring `context/` contracts from ops.
- Deleting any `opencode` session the ops pass did not create, or marking a feature `Completed` in `progress-tracker.md` on the builder's behalf.
- Reporting a block only in a card comment without notifying the engineer in chat, or giving duration/ETA guesses instead of current state.
- Running `git` probes unconditionally on an acknowledged repo-less project instead of degrading cleanly (see Portability).

## Verification

Before closing an ops intervention:

- [ ] Active kanban board verified (`hermes kanban boards switch <project-slug>`) and `kanban show` / `kanban log` inspected.
- [ ] For completed cards: commit SHA, `feat-<NN>` tag, clean working tree, zero forged `context/` diffs, `_stale:_` markers, and tracker artifact counts all checked.
- [ ] Any engineer decision written to a card comment before unblocking or reviving from `triage`, routing resumption to the original `ses_<id>`.
- [ ] Status reply reports verifiable board/session state (and `"running degraded, no git"` whenever applicable).

## Portability

Runs on any Agent Skills client across macOS, Linux, and Windows. When a project runs in engineer-acknowledged **degraded, no-git mode**:
- Replace `git rev-parse` / `git tag` checks with physical file existence and content checks (`test -f` + read).
- Report plainly that a builder's `"committed"` claim cannot be falsified via `git status` on a repo-less tree (inspect the resumed session transcript instead).
- Compare `context/` files directly for contract drift, and run tracker-vs-artifact count checks as usual (they need no git).
- Label every degraded report `"running degraded, no git"`.
