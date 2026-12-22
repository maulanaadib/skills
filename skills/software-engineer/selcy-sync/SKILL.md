---
name: selcy-sync
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent
description: "Reconciles context/progress-tracker.md against the repository, verifies the Context Bundle State manifest against disk, and detects standards-to-spec or tracker-to-spec contract drift without rewriting specs. Use after editing any context/ file by hand, after /selcy-grill updates a standards file, or after a feature or wave lands."
---

## What this skill does

Closes the loop on a completed change, and closes the one real gap the bundle has: nothing forces a builder to notice that a context file changed after the specs were written.

The bundle is a set of contracts. A standards file is a contract every feature spec inherits. When you edit one by hand, every spec that depends on it is now potentially stale, and the next `/selcy-implement` chat will read a spec whose details no longer match the standards it is supposed to follow. This skill is what catches that.

Run it in two situations:

- **After you edit a `context/` file by hand.** Especially a standards file, the stack table, or the env var table.
- **After a feature lands.** To reconcile `progress-tracker.md` with what the repo actually shows.

## Commands

- **No argument** → reconcile everything below, in order.
- **`stale`** → only the drift check (Step 2). Fast; use it to see what a manual edit broke.
- **`progress`** → only the progress-tracker reconciliation (Step 1).

## Execution

### Step 1: Reconcile progress-tracker.md

Read the repo, then read `context/progress-tracker.md`.

**No git in this project** → Step 1's evidence checks lose their primary instrument, because "verify the evidence exists" was `git log` / `git show` work. Do not skip the reconciliation and do not fake the evidence: compare the tracker's claims against **what is on disk** — the files the Completed row names exist, are non-empty, and are newer than the feature's In Progress line; the tests the row names exist as files; the feature's source files are present and importable. Say in the report **"reconciled without git, disk evidence only"**, and name what that cannot see: a file that was written and later reverted to a stub, a feature whose code was deleted after the row was written, a commit-less working tree that mixes two features' changes into the same files. A tracker verified against disk alone is a weaker verification, and the engineer reads the verdict knowing which instrument produced it.

**Structural check first.** The tracker is the loop's single source of truth, so its shape is a contract, not a convenience. Verify these required sections are present, in order: `Current Phase`, `Current Goal`, `Completed`, `In Progress`, `Next Up`, `Open Questions`, `Architecture Decisions`, `Session Notes`, `Context Bundle State` (optional `Design` and `Models` sections may appear between `Architecture Decisions` and `Session Notes` when `/selcy-design` or `/selcy-orchestrator` is used). A missing required section is a **flag, never a rewrite** — name the missing one in the report and stop there, because a tracker that lost a section lost it for a reason, and sync writing it back would invent the content. `Context Bundle State` missing specifically means the bundle predates that section: flag it and name the fix (`/selcy-sdd specs` does not add it; a one line `/selcy-debt`-style manual add does), rather than leaving the engineer to guess why the flag appeared.

For each feature the tracker lists:

- **Completed** → verify the evidence exists: the code, the tests, the commit. If the repo shows the work but the tracker does not say Completed, correct the row. If the tracker says Completed but the repo shows no evidence, flag it; do not silently revert it, because the engineer may know something the repo does not show.
- **In Progress** → verify the work is partway. If the repo shows it finished, propose marking it Completed and running `/selcy-check` to confirm.
- **Next Up** → verify nothing in the repo already built it. If something did, flag it: either the feature was built without a spec, or the tracker is behind.
- **Team mode (`context/status/*.md`):** on multi-developer repos using per-feature drop-in status files to avoid merge conflicts ([references/team-mode.md](references/team-mode.md)), roll completed drop-ins into `progress-tracker.md` and preserve every teammate's `In Progress` owner/branch row.

Surgical edits only. Correct a cell, never rewrite the file. Flag unexpected state instead of clobbering it.

**Every manifest entry is verified against the disk it names.** The
structural check above only tests that `## Context Bundle State` exists —
that catches a section lost, not an entry that lies. So read each entry the
section carries and check it against the file it names:

- An entry that says the file **exists** → the file exists on disk,
  non-empty. A manifest that claims `error-handling.md — exists` when the
  file was never written (or was emptied) sends the next chat to read a
  file that is not there, and that chat cannot tell the difference between
  "the bundle lied" and "the file was deleted" — it inherits the confusion
  either way.
- An entry that says the file **will appear when used** (`.reviews/`,
  `debug-log.md`, `decisions/`) → the file **does not** exist yet. An entry
  that promises a file will appear later, for a file that already sits on
  disk, is drift of the same class: the manifest describes a state the
  project left behind.
- An entry that is **informational** (`docs/prd.md` as the sdd input) →
  the file exists, or the manifest says why not.

A mismatch is a **flag, never a correction**: name the entry and the path
you checked, and report observed versus claimed. Sync does not know whether
sdd forgot to write the file or the engineer deleted it, so it does not
guess — but the next chat knows, because the report says the manifest entry
could not be trusted. A manifest whose contents are verified is what makes
`## Context Bundle State` a contract; a manifest whose section was checked
and whose entries were not is a declared contract that nobody read.

Session Notes is the one section that does grow without bound, because findings land there when they have nowhere else to go. When it carries a bug that predates the feature being tracked, or a gotcha the next chat needs, point at `/selcy-debt` as the file that owns those. Sync reconciles progress; it does not migrate findings.

### Step 2: Drift check (the reason this skill exists)

**Read the stale markers first, mechanically.** Before any comparison, grep the tracker's `## Session Notes` for `_stale:_` lines — the marker `/selcy-grill` writes when its resolution changed a standards file, and the form a hand-edited file does not have. Each line names a file that changed and what changed in it; those files are the drift check's starting set, and each one gets a per-drift report below whether or not the comparison below independently finds drift, because a decision marked stale is a claim the loop has already made and sync's job is to carry it, not to re-derive it. Once the drift check for a global standards `_stale:` marker finishes and any affected specs are reported or flagged, append `[synced YYYY-MM-DD]` to that line (preserving the line as history while silencing `verify-gate.py --mode pre-build`'s unresolved global-stale warning). A tracker with no `stale:` lines does not mean nothing drifted — hand edits leave no marker — so the full comparison below still runs every time. The marker is the subset the loop already knows about; the comparison is what catches the rest.

For each standards file and each foundation file the specs depend on, compare it against every feature spec that references it — **mechanically first, by pattern, then by reading.** A prose-only comparison is a verdict by eyeball: the reviewer reads two files and decides whether they agree, which finds the drifts the reviewer happened to notice and misses the ones that differ by one word in a table cell. Run the grep, get candidate pairs, then read them:

- **architecture-standards.md** → does any spec place its feature in a module this file no longer names, or cross a boundary this file no longer allows?
- **security-standards.md** → does any spec describe an auth, authorization, or validation approach this file contradicts?
- **error-handling.md** → does any spec define an error shape or category this file no longer defines?
- **testing-standards.md** → does any spec promise tests this file no longer requires?
- **data-model.md** → does any spec reference an entity, column, or index this file changed or removed?
- **architecture-context.md** → does any spec name a stack entry, an invariant, or an env var this file no longer has?

**The mechanical pass — a candidate list, not a verdict.** Each row above names a relationship; grep it before you read it, because a discrepancy that survives reading is almost always one the eye smoothed over. For each standards file `S` and each spec that references it:

1. **Entity and field names.** Extract the identifiers `S` defines — entity names, column names, env vars, error categories, invariant numbers — and grep the spec for each one. A name in the spec that `S` no longer defines is a candidate; a name in `S` that no spec cites is a candidate of the weaker kind (possibly dead standard, possibly unbuild spec — say which question it leaves).
2. **The rule the spec quotes.** When a spec restates a rule from `S` — a threshold, a shape, a boundary — the two statements must be compared verbatim, and the mechanical form of that is a diff of the two passages, not a memory of whether they agreed. A threshold that moved by one digit is invisible to a reader who "mostly recalled" the old value.
3. **Cross-file agreement between the two halves.** Two specs can each agree with `S` and still disagree with each other on the same behavior — the D1 class. When a name appears in two specs, and `S` defines it once, the two specs' uses must match each other as well as `S`.

A grep hit is a **candidate**, never a finding: the same rule that governs `/selcy-check`'s greps governs here — a comment, an example block, or a legitimately quoted example string can match. Read the matched region before reporting it, and report what the code or spec actually says at that spot. A drift report built entirely on "the pattern matched" is a report that has not been verified, and the engineer who acts on it burns an afternoon regenerating a spec that was fine. The mechanical pass exists to widen what the comparison notices, not to replace the reading that makes the finding real.

For each drift found, report:

- the file and line that changed,
- the spec and section that now contradicts it,
- the recommended fix, which is almost always: regenerate that spec with `/selcy-sdd specs <feature>`.

**This skill never rewrites a feature spec.** It detects and reports. Regenerating is `/selcy-sdd`'s job, because regeneration may surface a new owed decision that needs a panel.

**Tracker↔spec drift — the claim versus its own contract.** A third drift
axis, and the one the loop feels first: the tracker claims a feature reached
a state its spec's `## Check When Done` does not support, and every later
chat inherits the claim. For each feature the tracker lists as **Completed**
or **In Progress**, compare what the tracker's row asserts against the
spec's own checklist:

- The tracker row says an item is done, or the Session Notes claim a
  behavior works, but the spec's `## Check When Done` never asked for it →
  the claim is ungrounded: it may well be true, but the feature's contract
  does not cover it, so nothing would catch it if it stopped being true.
- The tracker row says the feature is **Completed** while a `## Check When
  Done` item has no evidence of being run → the highest-stakes drift in the
  bundle: a closed feature whose contract was never fully exercised. Flag it
  as such, because the fix is not a line edit — the item must be run, by
  `/selcy-check verify`, or the spec must be regenerated because the item is
  wrong.
- The tracker row claims a **count** ("two drift findings fixed", "one
  shortcut installed") → count the artifacts it names, exactly like
  orchestrator-ops's completion check does: `context/.reviews/<feature>.md`
  for findings, `context/debt.md` for shortcut rows. A count that does not
  match the file is drift of the same class as a mismatched tag.
- The Session Notes describe the feature's behavior differently than the
  spec's `## Goal` or `## Design` describe it → the tracker's version is
  what the next chat reads first, and it is the one nobody ratified.

For each tracker↔spec drift found, report the tracker line, the spec
section, and the recommended fix: an evidence gap on a Completed feature
routes to `/selcy-check verify <feature>`; a spec that no longer says what
was built routes to `/selcy-sdd specs <feature>` for regeneration. Both are
reports — sync never runs the verification and never rewrites the spec, for
the same reason as the standards drift above: regeneration may surface an
owed decision that needs a panel, and a claim about evidence is a question
for the engineer, not a cell edit.

### Step 3: Flag what it must not touch

Report, without editing:

- **Curated prose** in any context file: prose the engineer wrote by hand, as opposed to fields the bootstrap generated. When unsure whether a passage is curated, flag it as a conflict and let the engineer decide.
- **A spec whose feature is In Progress.** It is being built right now; syncing it mid build would change the contract under the builder. Flag it and come back after the feature lands.
- The feature list itself. Adding, removing, or reordering features is `/selcy-sdd`'s.

### Step 4: Report

In plain language:

- What was reconciled and corrected (with the exact cells).
- What drifted, and the exact `/selcy-sdd specs <feature>` command to fix each.
- What was flagged and left alone, and why.

Keep it short. It is a report, not an audit document.

## What this skill never does

- Never rewrites a feature spec, even one it found stale.
- Never rewrites curated prose.
- Never edits a spec whose feature is In Progress.
- Never changes the feature list.
- Never clobbers unexpected state; it flags it.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "This spec drifted from `security-standards.md` by one line — I'll update the spec right now." | Rewriting a feature spec can hide a new owed decision. Report the drift and route to `/selcy-sdd specs <feature>`. |
| "`## Context Bundle State` exists, so the manifest must be accurate." | Presence does not prove accuracy. Verify every `exists` and `will appear when used` path against disk. |
| "I'll quickly resolve this `progress-tracker.md` merge conflict by accepting ours." | Dropping a teammate's branch rows destroys shared state. Follow [references/team-mode.md](references/team-mode.md) union rules. |

## Red Flags

- Rewriting a stale feature spec, editing an `In Progress` spec, or clobbering hand-curated prose inside `context/`.
- Reporting pattern-grep matches as drift without reading the matched passage to rule out comments or examples.
- Silently fixing a missing required tracker section instead of flagging it.

## Verification

- [ ] Required tracker sections checked in canonical order and every `## Context Bundle State` entry verified against disk (and `context/status/*.md` rolled up in team mode).
- [ ] `_stale:` markers and mechanical standards-to-spec / tracker-to-spec drift checks ran and verified by reading matched regions.
- [ ] Zero feature specs rewritten, zero `In Progress` specs touched, zero curated prose clobbered.
- [ ] Short report lists exact cells reconciled, every drifted spec with its `/selcy-sdd specs <feature>` command, and items flagged untouched.

## Portability

Any Agent Skills client on macOS, Linux, Windows. `git` is the only required CLI — **on projects that have it**. A project with no repository is a first-class case, not an error: Step 1 reconciles against disk evidence and names the weaker instrument in the report (above), and Step 2's drift check never needed git, because it compares files to files. A skill that silently assumes git collapses on the projects that lack it; the named fallback keeps the reconciliation honest about what it could and could not see. Other shell snippets are POSIX reference; use your agent's cross platform file tools. Runs inline on the main thread; the drift check is reading and comparing, which the main thread does directly.
