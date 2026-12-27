---
name: selcy-implement
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent, AskUserQuestion
description: "Builds one feature spec from context/feature-specs/ into working, verified, committed code after gating mechanically on input coverage so no load-bearing rule is invented mid-build. Use when implementing a single numbered feature or change spec with /selcy-implement, or reworking a completed feature in its own dedicated chat."
---

## What this skill does

The builder. It turns one feature spec into working code, and it is the skill the `/selcy-sdd` bundle is shaped for.

`/selcy-sdd` runs once and writes the whole `context/` bundle. `/selcy-implement` runs once per feature, in its own new chat, and builds exactly one spec. Nothing else in the bundle is in scope for that chat.

It exists because a generic builder skill pointed at a different file convention cannot find this bundle. A builder that looks for specs under `docs/specs/` will not find one under `context/feature-specs/`, so it gates and asks questions whose answers are already written down. This skill reads the bundle where the bootstrap put it.

## The loop it serves

1. New chat. Run `/selcy-implement`, or `/selcy-implement <feature>`.
2. The builder resolves the feature, reads `AGENTS.md` at the project root, then the context files it names, then the one feature spec.
3. It gates: every value the build must produce has a named source in the bundle, or it stops and asks.
4. It builds, following the standards files as contracts.
5. It runs the spec's `## Check When Done`, then lint, typecheck, and tests.
6. It updates `context/progress-tracker.md` per the spec's `## Progress Tracker` section.
7. It commits per the spec's `## Commit and Push` section, on the branch the bundle named at planning time.
8. You close the chat. Next feature, new chat, same pattern.

Two rules keep the loop safe across chats:

- **One feature spec per chat.** Never two. A mistake in one chat must not touch another feature, and it is what makes each chat cheap to throw away and redo.
- **Progress lives in `progress-tracker.md`, never in chat memory.** If it is not written to that file, the next chat does not know it happened.

## Commands

One command, intent inferred from state:

- **No argument** → build the current feature: the one `progress-tracker.md` lists as In Progress, else the first one under Next Up.
- **`<number>` or `<name>`** → build that feature, resolved against `context/feature-specs/`. Match on the number prefix first, then on a name fragment. Ambiguous → list the matches and stop.
- **`rework <feature>`** → rebuild a feature already marked Completed. Asks first, because a completed feature usually means downstream features already depend on what it produced.

## Execution

### Step 0: Resolve the feature

Read `context/progress-tracker.md` first. Then:

- No `context/` bundle at all → stop. Tell the engineer to run `/selcy-sdd` first on a new project, or `/selcy-audit` on a codebase that already exists; there is nothing to build from either way.
- No feature spec found for the argument → stop, and list what is in `context/feature-specs/`.
- Feature already Completed and this is not a `rework` → warn, and ask whether to rework or pick another.
- Otherwise → proceed, and say in one line which feature you resolved and how.

### Step 1: Load the bundle (Progressive / Selective Read)

Read `AGENTS.md` at the project root, `context/progress-tracker.md`, and the **single target spec** first (Tier 1). Then read **only** the Tier 2 standards files listed in the spec's `## Context Needed` (or matching the surfaces the spec touches in `AGENTS.md`'s routing table — e.g., skip `ui-context.md` on pure backend features, skip `product-context.md` / `project-overview.md` unless a scope question arises). Do not blindly read all 13 files in `context/` on every feature: unnecessary context reads trigger early context compaction and slow down builds.

**Where it lives matters.** The read order is at the **project root**, not under `context/`, because that is the file agents auto-load. If you find a `context/AGENTS.md` instead, read it — it is a bundle from before the root convention, and the bundle is still the bundle — but say so in one line, because that project needs the one-time move `/selcy-sdd` documents.

**Read `context/debt.md` for the modules this feature touches, before you build.** `debt.md` is a bundle file the read order names: it holds pre-existing bugs and per-module gotchas, each owned by a feature or module. Before writing code, list the modules the spec's `## Touches` / `## Named services and surfaces` names, then check `debt.md` for each — `selcy-debt <module>` is the filtered read. A gotcha recorded there was paid for by an earlier chat; not reading it means paying for it again. If `debt.md` does not exist yet, say so in one line and continue — nothing is owed, the ledger is just empty. Never fix a row while building: it is out of scope, and `/selcy-debt` is what records it.

**Strict anti-compaction & turn-efficiency rules:**
- **Run the zero-token codebase symbol map once before searching `src/`:** execute `python3 <skill-dir>/scripts/codebase-map.py "<project-dir>"` (<0.5s, zero LLM tokens) so you immediately see every existing exported helper, service, domain type, and UI component per folder without burning 15–30 blind `ls`/`grep` turns.
- Do **not** read other feature specs. They are out of scope, and reading them invites scope creep.
- Do **not** read other features' `test/*.test.js` files before implementing — read `test/helpers.*` only if reusing shared fixtures, and read only the existing `src/` files named in `## Touches` or directly imported by this feature.
- **Batch package/type lookups and shell checks:** inspect installed package `.d.ts` files or run verification checks in one combined shell command (or via an available documentation MCP such as Context7) rather than dozens of single-line `grep`/`sed`/`ls` turns that each pay a full LLM round-trip.
- **Defer raster `.png` image reads until Step 4 visual verification:** during Step 1–3 coding, read `design/<NN>-*-ref.html` and `design/<NN>-*.md` (exact DOM structure and CSS custom-property tokens) instead of loading multi-hundred-KB `.png` screenshots into chat history early where they re-bill across every subsequent turn. Load `.png` files once at Step 4 when comparing live UI renders.
- Do **not** spend multiple turns probing tool/shell quirks in temporary directories when the standard test/runtime command is already settled in `package.json` or `context/testing-standards.md`.

The standards files (architecture, security, error handling, testing, data model) are contracts. A feature may add to them, never relax them. If a spec contradicts a standards file, the standards file wins, and you say so rather than building the contradiction.

**The spec's sections must agree with each other before any of them can be
built.** An internally contradictory spec passes every check this skill
makes *outside* the spec, because each section reads fine on its own: the
input coverage gate below checks the spec's values against the bundle, and
the bundle rarely contradicts the spec — the spec contradicts *itself*,
one section against another. Build that spec and the contradiction becomes
code, where it is found later by review, by a test, or by a user — never by
the stage that could have caught it for free. This gate runs on the one
spec you just loaded and nothing else, so it violates nothing in the
paragraph above: other feature specs stay unread.

Read the spec as a whole and cross-compare its sections on the **same
behavior**:

- **`## Goal` vs `## Implementation`.** A behavior the goal promises that
  the implementation never names — a promise with no plan — or an
  implementation step that exists for a behavior the goal never claimed —
  a plan with no promise, which is scope creep written into the spec before
  any code exists to creep.
- **`## Implementation` vs `## Check When Done`.** Every `Check When Done`
  item must be verifiable from a behavior the implementation names: an item
  that tests a behavior the implementation never names is a contract no
  builder can satisfy, however hard they work. The reverse case —
  implemented behavior with no verifying item — is a coverage question, and
  it belongs to the gate below, not here; this gate hunts *contradiction*,
  and mixing the two dilutes both.
- **`## Scope Limits` vs `## Goal` and `## Implementation`.** A limit that
  excludes a behavior the other sections name. Scope limits are the spec's
  "we are not doing this"; when another section quietly does it, the limit
  is not a limit, and the builder will follow whichever half they read
  last.
- **`## Design` vs every section that describes behavior.** A state,
  surface, or interaction `## Design` draws that no other section carries,
  or one another section names that `## Design` omits.

A contradiction found here is a **stop, not a judgment call**: name the two
sections, the behavior they disagree on, and quote the exact words on each
side — the engineer needs both halves to fix the spec, not your summary of
them. Route it the same way the coverage gate routes a decision it cannot
answer: **regenerate** via `/selcy-sdd specs <feature>` when the
contradiction is load bearing (it came from planning, and planning owns
it), or **answer now** when it is one stray bullet the engineer can strike
or repair, so the fix lands in the spec before any code exists to be wrong
about it. Never silently pick a side and never build to the section that
"looks more likely": a spec that disagrees with itself has no more likely
side, and whichever half you build, the other half becomes the bug report.

### Step 2: The input coverage gate

Before writing any code, enumerate every value this build must produce, compute, or display. Take them from the spec's `## Goal`, `## Design`, `## Implementation`, and `## Check When Done`. For each, ask: does the bundle name where it comes from?

A named source is any of these:

- an input the spec names,
- a database column or entity in `data-model.md` or in the spec,
- a derivation from a value the spec or `architecture-context.md` names,
- a prior decision recorded in a standards file or in `architecture-context.md`,
- an environment variable in the `architecture-context.md` env var table.

Any required value with no named source is an owed decision. Do not judge this by introspection. A build model rationalizes a real decision as "just wiring" and waves it through. Enumerate the values, then check each against the bundle. Mechanical, not intuitive.

Also owed, without enumerating:

- a provider, library, or integration not already in the stack table or the env var table,
- **A whole page or screen whose composition `ui-context.md` and the spec together do not pin down.** This is exactly what `/selcy-design` exists to settle: if the spec carries a `## Design Reference`, the mockup (and its exported `design/<project>-ref.html`) is the named source for the page's composition, and this bullet is satisfied by it.
- **A behavior that is not trivial (search, generation, wizards, payment flows)**,
- **A permission or ownership rule (who may read or mutate what)**,
- **Money or timezone handling, if the bundle never settled the rule and this feature touches it.**

**Too big for one run.** A spec with more than ~8 `## Check When Done` items, or one whose surfaces span 3+ independent domains (e.g., reporting API + background job + full web UI), will not fit cleanly in one build session — the builder will hit context compaction and thrash late and expensively. If the spec crosses either threshold, **stop before writing code** and route back to `/selcy-sdd specs <feature>` to split it into 2–3 atomic issue specs (`04a-*`, `04b-*`, `04c-*`) with disjoint `## Touches` so parallel wave workers can build them concurrently. This is not a refusal to build; it is the gate catching a planning problem at the cheapest moment. A spec already under the thresholds builds normally.

**Design reference wins.** If the feature spec names a `## Design Reference`
(`design/NN-*.md` + `design/NN-<slug>-ref.html` + PNG from `/selcy-design`, or a
reference PNG at the project root), build the UI to that frame:
layout, hierarchy, and states follow the prototype, not a fresh reading of the
tokens. If the prototype contradicts `ui-context.md`, the prototype wins and
you say so in the handoff (the engineer updates `ui-context.md` from the
prototype afterward — a design that was seen beats a file that assumed). What
the prototype cannot answer (tokens it never shows, states it never draws)
falls back to `ui-context.md` normally. Never redesign a referenced screen
from taste.

**`-ref.html` is a contract, not code to copy.** The exported HTML from Open
Design carries the DOM structure and the exact tokens (colors, fonts, spacing,
radii) the mockup used — typically plain self-contained CSS with `@media`
breakpoints and CSS custom properties (`--primary`, etc.). Inspect what the
export actually contains rather than assuming Tailwind CDN or fixed-width
wrappers, and check `design backend:` in `ui-context.md` for host context.

What every mockup export lacks, and what you must always replace because no
design tool can know it:

- **Dummy links** (`href="#"`) → the project's real routing.
- **Hardcoded sample data** (`#ORD-7841`, names, numbers) → the API,
  database, or state the spec names.
- **No data fetching at all** → the real calls, loading, error, and empty
  states. A prototype has no `fetch`, no handler, no validation, no auth —
  all of that is yours to write from the spec.

Treat it as the source of truth for **structure and token values**; convert
fixed pixel layout into fluid layout (flex/grid + the project's standard
breakpoints) while keeping the token values and the DOM order. When a
`-ref.html` exists, your handoff must include a compliance note: what
followed the mockup, what deviated, and the reason for each deviation
(always write it to `docs/CHECK.md` — enforced mechanically by
`verify-gate.py --mode post-build` whenever `design/<NN>-*-ref.html` exists,
even if `## Touches` lists only UI source files; include the
`check-design-artifact.py --verify-live-css` token-parity result). The mockup frames
themselves may disagree with each other (a field drawn as an empty box in
the desktop frame but a filled input in the mobile one); when they do, follow
the frame the spec's `## Design Reference` names as authoritative, and
record the conflict in the compliance note instead of silently picking.

**Gate passes** → Step 3. Say in one line that it passed, so the engineer knows the build is grounded.

**Gate fails** → do not invent. Present what is owed as a decision panel, one question per owed decision, batched up to four, each with options and one marked `(recommended)`:

- **Answer now** (recommended when the engineer knows it and it is this feature's business rule): the answer is written into the spec and into `context/.sdd-state.md`, then the build continues.
- **Regenerate the spec**: route to `/selcy-sdd specs <feature>`, when the decision is load bearing and touches more than this feature. Stop this chat; the next `/selcy-implement` picks up the regenerated spec.
- **Build on a flagged assumption**: record the assumption in `progress-tracker.md` under Open Questions as decision debt, build on it, and say plainly it is unratified. Cheap and honest; the debt stays visible until someone settles it.

Never silently pick. An unnamed source is exactly the failure the bundle exists to prevent.

### Step 3: Build

Build inline on the main thread. Track which slices the feature needs:

- **UI**: components, pages, layouts, routes.
- **Logical**: API routes, services, data layers, business logic, integrations.
Most features are both.

Install dependencies just in time: only what this feature's `## Implementation` names, not every library the stack table lists. Each later feature installs its own.

**Safe non-destructive scaffolding (`00-project-setup` and any generator CLI).** Never run a framework initializer or generator with `--overwrite`, `--force`, interactive *"Remove existing files"*, or `rm -rf *` directly against a project root that already holds `AGENTS.md`, `context/`, `design/`, or `docs/`. Always scaffold into a temporary directory (e.g. `.scaffold-tmp`), delete the template's inner `.git/`, copy the generated application files into the root without overwriting protected paths (`AGENTS.md`, `context/`, `design/`, `docs/`, `.git/`), remove `.scaffold-tmp`, and confirm every `context/` file remains intact. When configuring Next.js 16+, set `agentRules: false` in `next.config.*` so `next dev` never auto-rewrites the protected root `AGENTS.md` across worktrees.

**Verify third-party APIs against the installed version before writing calls (source-driven gate).** Before using a non-trivial library, framework, ORM, or external SDK, read its resolved version from the lockfile or installed package and verify the exact signatures against local type definitions/source or versioned official docs — never from training memory. See [references/source-verification.md](references/source-verification.md). If the installed version and memory disagree, the installed version wins; if neither types nor docs can be verified, probe the package or flag the assumption in `progress-tracker.md` instead of guessing.

**Write real code, then run it.** The product of this step is working files on disk plus a run that exercised them — not a plan, not a set of notes, and never an analysis followed by exit 0. A builder that writes "the approach would be…" and stops has produced documentation, and documentation cannot fail a lint or a test. Concretely: create or modify the source files, then execute something that proves them (the run command the stack uses — type check, lint, the app itself), then report the observed result. If the work is genuinely blocked, the only honest move is to say so and stop with the blocker named — never to describe what you would have done and exit cleanly. A clean exit with no code in the diff is the failure mode; the check that catches it is a non empty diff plus a real run before Step 4.

Follow the standards files. They are not suggestions. In particular:

- Validate input at the boundary, before any logic runs, the way `security-standards.md` states.
- Return errors in the shape `error-handling.md` defines. Never invent a new error shape mid feature.
- Ship the tests `testing-standards.md` requires for this feature in the same feature, never deferred.
- Put the feature in the module `architecture-standards.md` names. If the feature seems to cross a module boundary, that is a scope question, not a design choice. Stop and say so.

Respect `## Scope Limits`. It lists what the feature deliberately does not do. "Do not add persistence yet" is the line that stops a canvas feature from becoming a persistence feature. If the build seems to need something the scope limits exclude, that is an owed decision, not a license to expand.

**Reuse existing project modules & avoid duplicate boilerplate (100% subordinate to SELCy contracts).** Fulfill every requirement in the feature spec, `architecture-standards.md`, `security-standards.md`, `error-handling.md`, `testing-standards.md`, and `design/<NN>-*-ref.html` in full — never cut a specified behavior, UI state (`loading`, `empty`, `error`), validation rule, or required test in the name of brevity. To implement that full contract cleanly without duplicate helpers or speculative bloat:
1. Check the Step 1 `scripts/codebase-map.py` output first: if a shared helper, error envelope, auth guard, formatter, or UI primitive already exists in `src/`, reuse it the way surrounding code does instead of writing a second copy.
2. Prefer standard library / native platform features and dependencies already listed in `architecture-context.md` / `package.json`; never add a new third-party package for a few lines of logic.
3. Do not invent single-caller wrapper layers, speculative configuration flags, or `"for later"` abstractions outside `architecture-standards.md` and the current spec.
4. **Caller blast-radius check:** before changing the signature, return shape, or behavior of any function/type already imported elsewhere, `grep` all callers across `src/` and `test/` in one batched command and update affected callers and tests in the same commit.

A shortcut taken on purpose is honest only when you also write down where it breaks. When you deliberately choose the smaller solution over the robust one, mark it in the code:

```
shortcut: <ceiling>, <when to upgrade>
```

One line, next to the code it describes: the **ceiling** is the limit where the shortcut stops being safe, the **trigger** is the event that says it is time to fix it. `// shortcut: cache in memory, fine to 50 active users — move to redis when we pass that` is a decision the next chat can read. A shortcut with no ceiling is not a shortcut, it is an unnoticed debt — and a shortcut that collapses under a load it never named is a production incident that the ledger predicted.

**The marker is a pair, not a comment.** Writing it in the code is half the contract; the other half is a row in `context/debt.md`. When you install a shortcut, append a `shortcut:` row there — the marker text, the module it lives in, the feature that installed it — so the ledger has it even for a reader who never opens that file. `/selcy-debt shortcuts` greps the repo for `shortcut:` comments and builds its ledger from them; a marker with no debt.md row is invisible to a chat that reads only the ledger, and a debt.md row with no in-code marker is invisible to `/selcy-debt shortcuts`. Write both, in the same step.

**An ambiguous CLI choice is a shortcut, not a guess you outgrew.** The stack's run, test, and lint commands are the most consequential unknowns a builder touches: three flags could all plausibly be the right one, the project has no precedent because it is new, and the wrong pick runs the suite against the wrong thing and reports green. When the command is genuinely ambiguous — two invocations both look correct and no standards file, `AGENTS.md`, or existing script names which one — pick the one that works, prove it runs (Step 3's "write real code, then run it"), and mark the call with the same `shortcut:` pair: `// shortcut: using `npm test -- --filter=feat-02` until the suite grows past 200 files — move to a per-module runner when it does`. The ceiling is what makes the guess legible: the next chat inherits a chosen command with its expiry date instead of inheriting a mystery and re-deriving it. A command chosen arbitrarily and left unmarked is a decision every future chat re-litigates in isolation; a command chosen and marked is settled once, and `/selcy-debt shortcuts` is what surfaces it when the ceiling arrives.

Never cut what the spec or the standards name: validation at trust boundaries, error handling that prevents data loss, security, accessibility, the rollback path (the down script, the retained previous tag, the kill switch), the SLO a service must meet, anything `## Check When Done` claims. Trim the code; keep the contract.

### Step 4: Self check

Run, in order:

1. Every item in the spec's `## Check When Done`. Each is a claim about the built feature; verify it, do not assume it.
2. Lint and typecheck.
3. The test suite, if `testing-standards.md` requires tests for this feature.
4. If `design/<NN>-*-ref.html` exists, run `check-design-artifact.py "<project-dir>" --feature <NN> --strict-tokens --verify-live-css <ui-src-dir>` and record the compliance note in `docs/CHECK.md` before committing (enforced by `verify-gate.py --mode post-build`).
5. **Clean up disposable runtime resources:** stop and remove any temporary Docker containers (e.g., per-worktree disposable Postgres via `docker rm -f <container>`), temporary background dev servers, and scratch files under `/tmp` / `os.tmpdir()` that **this** build started before committing/handing off. Never remove shared services or another worktree's active container.

A red item is a stop condition, not a thing to commit around. Fix it before Step 6. If an item cannot pass because the spec itself is wrong, that is an owed decision: go back to Step 2, do not silently build something else.

**Post-build anti-slop gate — mechanical, not taste.** After the checks above
and before the tracker moves to Completed, grep the code **this feature**
produced for signatures that cost nothing to check and everything to ship:

- A production `console.log` / `print` / `fmt.Println` left in a path that is
  not the logger. A debug print in production is a future log line waiting to
  carry a secret.
- `TODO` / `FIXME` / `XXX` this feature wrote itself. A TODO written by the
  feature that owed the work is a debt that never gets a ledger row: if it is
  real work it goes to `/selcy-debt` with a named ceiling (the marker is a
  pair, not a comment — Step 3), and if it is not real work it is deleted.
- **Ledger rows this feature's fix left open.** Read `context/debt.md` for
  rows whose owning feature is this one, and for rows whose bug this
  feature's diff addresses. A bug that was fixed and whose ledger row still
  reads `status: open` produces the inverted report downstream: the next
  review sees the row, finds no bug, and writes a **nit that references a
  bug that does not exist** — a report that is wrong about code that is
  correct, and the engineer who reads it distrusts both the ledger and the
  review. Closing is not assumed by the fix; it is written: change the row
  to `status: closed` with the commit/feature that closed it, or if the
  fix only addresses part of the bug, say the part and leave the row open
  with that note. Never leave a fixed bug open in the ledger, and never
  close a row silently — both are the ledger lying to the next chat.
- Hardcoded secrets and credentials — API keys, tokens, passwords, connection
  strings in source. Check each is read from the environment or the env var
  table, not embedded. This one is never "legitimate": a found hardcoded
  secret is a fail, not a round.
- Commented-out code blocks. Yesterday's diff, kept where no diff tool will
  ever show it. Delete it; the repo remembers.
- `catch` blocks that swallow — empty `catch (e) {}`, `except: pass`, a
  `try` whose handler returns a silent default. A failure path that cannot
  fail out loud is a bug that waits for production, and it is the same
  envelope `error-handling.md` defines a shape for.

**A hit is not always a bug, and a clean grep is never a pass.** Fix what is
real, max 2 rounds: a `console.log` in a CLI's own verbose output may be
legitimate, and a TODO inherited from before this feature is not this
feature's to pay — name it and leave it. Whatever survives 2 rounds, or is
legitimately kept, is named in the handoff (Step 7) as a known-sloppy area,
not left for the next chat to rediscover. **The build is never blocked by
this gate**: the tracker moves to Completed either way, and the report
carries what is not clean, so the engineer decides what to pay for and what
to carry.

### Step 5: Update progress-tracker.md

Per the spec's `## Progress Tracker` section, which names the exact fields. Move the feature from Next Up to In Progress (if it was not already), then to Completed when Step 4 passes. Add the open questions the feature raises or resolves, the architecture decisions it records, and one line of session notes so the next chat can resume.

**When a feature moves to In Progress, stamp the row with an ISO
timestamp** (`In Progress — 2026-12-05T14:03Z`), and keep the stamp when
the row later moves to Completed. The timestamp is not decoration: skills
downstream read it as the feature's start point — `/selcy-test` Window 3
scopes a project with no git by "every file newer than the tracker's In
Progress timestamp", so a row with no stamp forces that window onto a
weaker scope source (the spec's own `## Implementation`, which cannot see
a file the spec forgot to name). Writing the stamp is the writer's half of
a contract the reader already depends on: a builder that never stamps it
leaves the test stage to choose between guessing a start point and falling
back silently, and the silent fallback is exactly the failure mode the
window contract exists to prevent.

Do not touch other features' rows. If this build turned out to cross a feature boundary, stop and say so instead of editing another spec's scope.

If the build surfaced a bug that predates it, in another feature's code, do not fix it here. Record it with `/selcy-debt` and finish this feature. Fixing another feature from inside this chat is scope creep in the exact shape this loop exists to prevent, and the finding would be lost when this chat closes.

### Step 6: Commit and push

Follow the spec's `## Commit and Push` section. The order is fixed:

1. `Check When Done` passes.
2. Tests pass.
3. Lint and typecheck pass.
4. Commit to the branch the spec names. The spec writes this, it does not ask: milestone mode → commit to `feat/<NN>-<slug>` branched from `milestone/<id>-<slug>` (never directly to `main`); feature branches → commit to the named branch; trunk-based on `main` → commit to `main`. Only when the spec names no branch at all do you ask, once, as a decision panel: milestone integration branch + `feat/<NN>` (recommended), feature branch per PR, or trunk-based on `main`. Never commit silently, and never pick the branch without asking when the spec left it open.
5. Commit with a message that names the feature, and **tag it `feat-<NN>`** — `git tag feat-<NN>` after the commit (or the spec's tag scheme when it names one). The tag is the checkpoint: a named, auditable point the feature can be rolled back to, and the marker the orchestrator's fan-in and the engineer's `git log` read. No tag means the checkpoint does not exist, even when the commit does.
6. Push. Never force push.

**Local-only is a first-class mode, not a fallback.** When the project has no
repository URL in state, or the spec's `## Commit and Push` says `local-only`,
stop after the commit and the tag: the local commit **is** the gate artifact —
the feature's checkpoint is proven by the committed state and the tag, and
nothing is missing because no push happened. Do not treat "not pushed" as
incomplete, and never invent a remote to push to. A spec that wants a push
names the remote; a spec that does not is local-only.

### Step 7: Handoff

Report in plain language: what was built, which `Check When Done` items passed, what was left as decision debt, and the exact next step, which is always: close this chat, open a new one, run `/selcy-implement` for the next feature.

Keep it short. It is a handoff, not a summary of the project.

## What this skill never does

- Never builds two features in one chat.
- Never edits another feature's spec, and never rewrites a standards file to make a build fit.
- Never deletes or overwrites `AGENTS.md`, `context/`, `design/`, or `docs/prd.md` (including during `00-project-setup` scaffolding or boilerplate cleanup).
- Never invents a value the bundle does not name.
- Never guesses third-party API signatures from memory when the installed version's types or versioned docs can be checked.
- Never commits on a red test or a failed check.
- Never picks the commit branch without asking, when the spec left the branch open. When the spec names it, commit to it — the engineer settled that at planning time.
- Never renumbers or rewrites the feature list; that is `/selcy-sdd`'s.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "This default/rate/permission is obvious — just wiring, no need to gate." | Rationalizing ungrounded values as wiring is how builders invent business rules mid-build. Run the mechanical Step 2 enumeration every time. |
| "I remember how this library's v4 API works; no need to check lockfile/types." | Version drift causes silent runtime bugs. Check the installed package's `.d.ts`/source or versioned docs first ([references/source-verification.md](references/source-verification.md)). |
| "I found a quick bug in another feature while here — I'll fix it too." | Cross-feature edits pollute diffs and break isolation. Record it in `/selcy-debt` and finish only this spec. |
| "Tests fail on an edge case, I'll tweak the spec or standards file to match." | Standards and specs are contracts. Stop and route a wrong spec to `/selcy-sdd specs` or `/selcy-grill`, never edit `context/` to force green. |

## Red Flags

- Exiting cleanly with an implementation plan/analysis instead of working code and a real observed run.
- Skipping `Check When Done` commands or committing with red tests, failing lint/typecheck, or uncommitted `context/` edits.
- Writing tests that overwrite or mutate tracked production files under `src/` or `public/` in-place (breaks parallel test runners and risks corrupting the repo on abort — inject temp fixture directories instead).
- Committing directly to `main` when the bundle chose milestone integration branches (`milestone/<slug>` + `feat/<NN>`).
- Running a framework initializer with `--overwrite`/`--force` or *"Remove existing files"* against the project root instead of scaffolding in a temporary directory.

## Verification

- [ ] Step 1 internal-consistency check and Step 2 mechanical input-coverage gate passed (zero ungrounded invented values).
- [ ] Non-trivial third-party APIs verified against installed versions/types; `context/debt.md` checked for touched modules.
- [ ] Every `## Check When Done` item, lint, typecheck, and required test suite passed on a real run; anti-slop grep ran.
- [ ] Disposable test containers, temporary dev servers, and scratch files started by this build were stopped/removed (shared and sibling worktree containers untouched).
- [ ] `context/progress-tracker.md` updated (with ISO timestamp), feature committed on the spec-named branch, and tagged `feat-<NN>`.

## Portability

Any Agent Skills client on macOS, Linux, Windows. `git` is the only required CLI. Other shell snippets are POSIX reference, not literal scripts: use your agent's cross platform file, process, and test tools. Builds inline on the main thread; the only subagents are read only scouts for exploring a large codebase, on the cheapest model. No interactive question picker → ask every panel as plain text with the same options and the same `(recommended)` marker.
