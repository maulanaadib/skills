---
name: selcy-debt
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent, AskUserQuestion
description: "Records pre-existing bugs with their owning feature, per-module operational gotchas, and blameless SLO-unit production postmortems in context/debt.md without fixing code inside the current feature's chat. Use when you uncover a bug outside the active feature's scope, learn a hard-won module gotcha, triage or resolve ledger entries, or write a post-incident postmortem."
metadata:
  invocation: explicit-preferred
---

> **Invocation guard:** Run write modes (record, resolve, triage, postmortem) only when explicitly invoked (`/selcy-debt`) or when a SELCy stage explicitly routes an out-of-scope bug/shortcut/gotcha here. Do not silently create or rewrite `context/debt.md` during an unrelated conversation without stating what is being recorded.

## What this skill does

The memory the loop was missing. Two things pile up in a running project and have nowhere to go:

1. **A pre-existing bug found while building feature N that belongs to feature M.** You are building the customers page and you find a bug in the auth flow. It is not a regression from your feature. It is not yours to fix inside this feature's scope. But if you do not write it down somewhere structured, one of three things happens: you fix it now and blow through the feature's scope, you write it in chat and the next chat never sees it, or you append it to `progress-tracker.md` Session Notes where it sits forever, unowned, until someone re-trips it.

2. **A gotcha.** Something the next chat has to know before it touches a module again. The seed script only works with the flag in a specific order. The E2E suite has to be started before the dev server, not after. The Dockerfile copies `prisma` before it can generate the client, so a schema change needs a clean build. These are hard won, expensive to relearn, and they currently accumulate without bound in Session Notes.

This skill records both, in one file, in a shape the loop can act on. It is the reason a finding made in feature 07's chat survives into feature 12's chat.

## When to run it

- **You found a bug that predates your change.** You were building feature N, the failure is in feature M's code, and reverting your change would not make it go away. Record it, then finish feature N.
- **You hit something and had to learn it the hard way.** You lost time to it. If the next chat would lose the same time, it is a gotcha.
- **`/selcy-check` failed on something your feature did not touch.** The verifier found a red item in another feature's surface. That is a pre-existing bug, not a regression; record it and the current feature's verdict stays honest.
- **`/selcy-audit` surfaced a finding.** A missing test level, a security check that is not there, an inconsistency between two files. The audit reports them; this skill is where they get recorded.
- **`/selcy-sync` flagged a drift nobody has fixed yet.** A spec contradicts a standards file. That is debt with a known fix.

Do not run it for a bug your own change introduced. That is `/selcy-debug`, in this chat, right now. Debt is for findings that outlive the chat that found them.

## The one rule that makes it work

**The bug gets an owner, and the owner is a feature, not a person.**

A finding with no owner is noise. `progress-tracker.md` Session Notes is a list of findings with no owner, which is why it grows without bound and why nothing ever clears it. This file gives every finding a home: the feature whose scope it falls inside, or `foundation` when it is cross cutting, or `unowned` when you genuinely cannot tell. Those three are the only options, and `unowned` is the one that means *triage me*.

## Commands

- **No argument** → record mode. You bring the finding, this skill writes it down.
- **`list`** → read only. Print the debt file grouped by owner, open first, resolved last. Use it at the start of a chat that is about to touch a module, to see what the last chat learned.
- **`<module>`** → read only, filtered. `selcy-debt auth` prints only the findings whose owner or module is `auth`. Run this before you touch that module.
- **`shortcuts`** → read only. Grep the repo for `shortcut:` comments and list them as a ledger — one row per marker, with the ceiling and upgrade trigger pulled straight from the comment. A shortcut is a deferral the builder took on purpose, named with its ceiling and its trigger; this command is what keeps a deferral from quietly becoming permanent. Flag any marker that names no upgrade trigger (`no-trigger`) — those are the ones that silently rot. Nothing found: `No shortcut debt. Clean ledger.`
- **`resolve <id>`** → mark one finding resolved. Takes a one line how, and the command or commit that fixed it. Does not delete the row; resolved rows are the audit trail that the debt was real and is gone.
- **`triage`** → two passes in one panel: (1) re-probe the `evidence` on every `status: open` row to catch stale bugs that were already fixed without closing the ledger row (propose `/selcy-debt resolve <id>` with observed proof rather than leaving phantom open bugs for `/selcy-check review`), and (2) assign an owning feature (`NN-name` or `foundation`) to every `unowned` finding. Use it when `unowned` rows accumulate or before a release sweep.

## Step 0: Find the file

`context/debt.md` at the project root, alongside the rest of the bundle. It is a bundle file, so the same rules apply: it is read by the next chat, it is not chat memory, and it is maintained surgically.

If it does not exist, create it from the structure in Step 3. If `context/` itself does not exist, this skill still works: write `debt.md` at the project root and say so. A project that has not run `/selcy-sdd` or `/selcy-audit` still finds bugs, and this is the thinnest possible record for them. If the project later runs `/selcy-audit`, the audit reads this file first, because it is the list of everything the code's previous maintainers already knew was wrong.

## Step 1: Classify the finding

Ask one question, and answer it from the code, not from memory:

**Is this a bug or a gotcha?**

- **Bug** → something is wrong. There is a wrong behavior in the running app. It needs fixing. Record: the symptom, the surface, the owner, the evidence.
- **Gotcha** → nothing is wrong. There is a trap in how the module has to be worked with. It needs *knowing*. Record: the module, the trap, the correct incantation, the cost of relearning it.

If you cannot tell, it is a bug. A gotcha you are unsure about is a bug you have not reproduced yet.

## Step 2: Assign the owner

For a **bug**, the owner is the feature whose scope the fix falls inside, never the feature that found it. Determine it from the code:

- Read the failing surface. Which feature spec built it? Check `progress-tracker.md` for the feature that owns the module the failing code lives in.
- Cross cutting, or in code every feature shares (a shared component, a shared util, the schema) → owner is `foundation`.
- No bundle exists, or the code predates the bundle → owner is `unowned`. Say plainly that this means *triage me*, and recommend `/selcy-debt triage` when the list grows.

The feature that found it goes in a separate field, `found-while`, and it is never the owner. This is the whole point: feature 07 finds the bug, feature 03 owns it, and feature 07's chat does not have to fix it to close.

For a **gotcha**, the owner is the module the trap lives in. Use the module name from `architecture-standards.md` if a bundle exists, or the folder name if not.

## Step 3: Write the row

Append to `context/debt.md`. Two sections, one shape each.

### Bugs

```markdown
### BUG-<n> — <one line symptom>

- **status**: open
- **owner**: <feature name, `foundation`, or `unowned`>
- **found-while**: <feature being worked on when it was found, or `audit`>
- **surface**: <the route, component, function, or file where it shows up>
- **evidence**: <how you know. The failing assertion, the error, the repro step. Not a guess.>
- **impact**: <who hits it and when. One line.>
- **fix scope**: <one line on what fixing it touches. Leave blank if you do not know; do not guess.>
- **recorded**: <date>
```

### Gotchas

```markdown
### GOTCHA-<n> — <one line: the trap>

- **module**: <the module or folder the trap lives in>
- **the trap**: <what a reasonable person would do, and why it fails>
- **do this instead**: <the exact step or order that works>
- **cost of relearning**: <one line: the time or the failure mode it caused>
- **recorded**: <date> by <feature or chat that learned it>
```

Numbering continues from the highest existing id in the file. Never renumber, never recycle an id, never delete a row. Resolve in place by editing `status`.

Rules that apply to every row:

- **Evidence or it does not go in.** "The select component is broken" is not a finding. "Every `Select.Value` renders `undefined` because the shared wrapper does not forward the slot prop, reproduced on `/customers` and `/settings`" is a finding. If you cannot state how you know, you have not found it yet.
- **Write the fix scope only if you know it.** A blank `fix scope` is honest and useful; a guessed one becomes a wrong plan someone trusts.
- **One finding per row.** Two bugs found in the same investigation are two rows. A row with two owners is a row nobody owns.
- **Never write a fix into the row.** The row records the finding. The fix is `/selcy-implement` or `/selcy-debug` in a separate chat, scoped to the owning feature.

## Postmortem (after a production incident)

Run this section when an incident is over: an SLO was breached, or a new
feature caused production downtime. **Not** for a local build that fails —
that is `/selcy-debug`, in this chat, now. Postmortems are for failures that
reached users, and the file they produce is read at the next planning
conversation, so it must survive this chat.

**Blameless by construction.** Every sentence is about the system, not about
who pressed the button. A button one person can press without a second check
is a problem with the button, not the person. If a draft sentence names a
person, rewrite it on the mechanism they used: the permission, the tool, the
review step that was not there. This is not kindness — a postmortem that
names a person teaches the next person to hide the failure, and the failure
repeats.

```markdown
## POSTMORTEM-<n> — <two sentence summary>

- **date**: <YYYY-MM-DD>
- **impact in SLO terms**: <service>: <SLO> / <error budget spent>, <duration>
- **triggering change**: <the deploy, commit, or feature that began it>
- **timeline**:
  - <HH:MM> — <one event per line, only what was observed, not what was assumed>
- **root cause**: <the system condition that made this failure possible —
  "the migration had no down script", never "human error">
- **action items**:
  - <action> — owner: <feature or person>, due: <date>
  - <action> — owner: ..., due: ...
- **ledger link**: <one `shortcut:` row or debt row this postmortem produced>
```

Five parts, five rules:

1. **The summary is two sentences, placed first.** The rest of the document
   exists so a reader can trust those two sentences.
2. **The timeline is dated, event per line, observation only.** What was
   seen, in the order it was seen. Interpretation lives in root cause, not
   in the timeline — a timeline that mixes the two is unusable during the
   next incident, which is the only time it is read under pressure.
3. **Impact is stated in SLO units.** Not "users were affected" but which
   service, which SLO from `architecture-context.md`'s `## Service level
   targets`, and how much of the window's error budget the incident spent.
   A postmortem with no unit of impact cannot be compared to the next one,
   and cannot answer whether the system is getting better or worse.
4. **Root cause is actionable, never "human error".** If the cause is a
   person, the action is training, which no system can run; if the cause is
   a missing check, the action is a check, which the next deploy runs. Only
   the second kind of answer ever stops the third incident.
5. **Action items carry an owner and a due date**, because a postmortem
   without owners is a eulogy. The owner is a feature, a person, or
   `foundation` for cross-cutting work — the same three options as a debt
   row, so an action item and a debt row can refer to each other.

**Landing place.** The postmortem file goes to `docs/postmortems/
YYYY-MM-DD-<slug>.md`, and **one row** goes to this file — a `shortcut:`
row, a `GOTCHA-<n>`, or a `BUG-<n>` that points back at the postmortem file.
Every postmortem produces at least one lesson that outlives the incident;
the row is how the next chat meets it. Counting postmortems is not the
point — a postmortem with no row is a document nothing ever re-reads.

**Rule of three.** If a third postmortem names the same root cause, the
lesson is not "be careful next time" — it is a **missing guard**, and the
response is a conversation about the guard itself: an added preflight item,
a CI check, or a feature flag that must exist before the next deploy. State
it as a finding, and record it the same way this skill records every other
finding. Three same-cause postmortems with no system change between them
means the system has decided to keep this failure.

## Step 4: Say what the current chat should do

After recording, answer one question out loud: **does the current feature still ship?**

- **Yes, the finding is outside its scope** → say so plainly, finish the feature, and name the exact next step for the finding: a new chat running `/selcy-debug` or `/selcy-implement` scoped to the owning feature. This is the normal case, and it is the answer to the failure mode this skill exists for: the current chat does not have to fix a bug it did not make, and the bug does not get lost.
- **No, the finding blocks it** → the current feature cannot ship until the owning feature is fixed. Say so, and stop. Do not fix the other feature from inside this chat; that is scope creep in the exact shape this loop exists to prevent. Recommend a separate chat for the owner, and say the current feature is blocked on it.
- **Unsure** → ask, as a decision panel: ship and record, or block and fix. Never decide this silently.

## Step 5: Report

In plain language, in this order:

1. **The id**, so the engineer can refer to it: `BUG-4` or `GOTCHA-2`.
2. **The owner and the found-while**, in one line, because that distinction is the whole value: "BUG-4, owned by 03-auth, found while building 07-project-apis."
3. **What the current chat does now**, from Step 4.
4. **The exact next step for the finding**, as a command: `/selcy-debug` in a new chat scoped to 03-auth, or `/selcy-implement` if the fix is a small scoped change.
5. **Whether the debt file was created or already existed.**

Keep it short. The row is the artifact; the report is a handoff.

## What this skill never does

- **Never fixes the finding it records.** Recording is this skill's entire job. Fixing is `/selcy-debug` or `/selcy-implement`, in a chat scoped to the owner. A skill that both records and fixes will end up fixing from inside the wrong feature's chat, which is the exact scope creep this loop exists to prevent.
- **Never edits a feature spec or a standards file.** If the finding means a spec is wrong, that is `/selcy-sdd specs <feature>` to regenerate it, not an edit here.
- **Never deletes or renumbers a row.** Resolve in place. The resolved rows are the audit trail, and an id that changes breaks every reference to it.
- **Never records a bug the current change introduced.** That is `/selcy-debug`, now, in this chat. Debt is for findings that outlive the chat.
- **Never writes to `progress-tracker.md` Session Notes.** That is where the unbounded growth came from. The debt file replaces it for findings; Session Notes keeps one line per session for resume context, which is all it was ever meant to hold.
- **Never records a finding without evidence.** If you cannot say how you know, it is not a finding yet.
- **Never decides silently whether the current feature still ships.** When it is not clear, ask.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "This pre-existing bug is a 2-line fix — I'll just patch it right now." | Fixing out-of-scope bugs inside another feature's chat breaks isolation and test scoping. Record the debt row and fix it in its owning scope. |
| "The bug is fixed now, so I'll delete its row from `context/debt.md` to keep it tidy." | Deleting rows destroys the audit trail and breaks references. Resolve in place (`status: resolved` + proof). |
| "I'm pretty sure there's a race condition here, I'll log a BUG row without checking." | Every debt row requires observed evidence (file, command, or failure output). Unverified suspicion is not a finding yet. |
| "This bug was introduced by my current diff, I'll log it in `debt.md` for later." | Bugs your active change introduced belong to `/selcy-debug` now, never deferred into `debt.md`. |

## Red Flags

- Editing application code, specs, or standards inside `/selcy-debt`.
- Creating or mutating `context/debt.md` unprompted during an unrelated chat (violates explicit-invocation guard).
- Leaving `status: open` rows unprobed during `triage` (produces phantom bugs for `/selcy-check review`).

## Verification

- [ ] Mode (`record`, `list`, `<module>`, `shortcuts`, `resolve`, `triage`, or postmortem) executed without touching application code.
- [ ] Every recorded row has an owner (`NN-name`, `foundation`, or `unowned`), concrete observed evidence, and a valid status (never deleted/renumbered).
- [ ] `triage` re-probed open rows' evidence and routed any `unowned` items.
- [ ] Handoff names the exact follow-up command (`/selcy-debug` or `/selcy-implement`) and whether `context/debt.md` was created or updated.

## Portability

Any Agent Skills client on macOS, Linux, Windows. No interactive question picker → ask Step 4's question as plain text with the same options. Shell snippets are POSIX reference; use your agent's cross platform file tools for every file action.
