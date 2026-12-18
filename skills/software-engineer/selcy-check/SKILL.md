---
name: selcy-check
allowed-tools: Bash, Read, Grep, Glob, Write, Agent
description: "Verifies a built feature against its spec before closing: verify mode runs the real app to prove every Check When Done item with terminal/browser evidence, and review mode performs a read-only diff review on a different model ranked by severity. Use before marking a feature complete, when validating UI renders against Open Design reference frames, or when reviewing a feature diff against context/ standards."
---

## What this skill does

The gate before a feature is called done. Three modes, separate jobs:

- **verify** (runtime proof): run the real app and watch the feature behave. Proves it conforms to its spec, which green tests never reveal. Read only on code, writes nothing.
- **review** (fresh model code review): a senior read of the diff on a different model than the one that wrote it, because a model reviewing its own output shares its own blind spots. Writes ranked findings to `context/.reviews/`.
- **security** (mechanical scan + threat model): runs `scripts/security-scan.py` (secret scan, tracked `.env` check, dependency audit) and, when the feature touches auth, PII, money, or webhooks, fills the one-page STRIDE table in `docs/CHECK.md` ([references/threat-model.md](references/threat-model.md)).

None of these modes edits application code. verify points failures at `/selcy-debug` or `/selcy-implement`; review and security report findings for the engineer to fix or log in `context/debt.md`.

Green tests do not close a feature. A test suite proves the code does what the tests say; verify proves the tests say what the spec says.

## Pick the mode

First step, before reading anything. Look at what followed `/selcy-check`:

- Starts with **verify** (or `run`) → verify mode, fully.
- Starts with **review** → review mode, fully.
- Starts with **security** → security mode, fully.
- No mode word, or a feature name with no mode → do not guess, do not default. Show the options as plain text and stop:

```
Which check do you want? Type one:
  • verify    run the real app and prove the feature works against its spec
  • review    a fresh model senior read of the diff, ranked findings
  • security  secret scan, dependency audit, and 1-page threat model (auth/PII/money)
  • both      verify first, then review
```

Route on the typed word. Do not mix modes in one run; on `both`, verify first, then offer review.

## Resolving the feature

Same resolution as `/selcy-implement`: read `context/progress-tracker.md`, then match the argument (number or name) against `context/feature-specs/`. No argument → the current feature, the one progress-tracker lists as In Progress, else the last Completed. No bundle → stop, and tell the engineer to run `/selcy-sdd` first on a new project, or `/selcy-audit` on a codebase that already exists.

**Milestone scope (`review milestone <slug>`):** in review mode, passing `milestone <slug>` scopes the review to the entire milestone integration branch (`<base>..milestone/<slug>` or `<base>..HEAD` when checked out on it) across all specs completed in that milestone, writing one consolidated report to `context/.reviews/milestone-<slug>.md`. This avoids running heavy 4-lens LLM reviews on every intermediate feature while preserving full cross-feature + standing Definition of Done enforcement before the milestone PR lands.

## verify mode

1. Read the feature spec, then the context files the spec depends on. The acceptance contract is the spec's `## Check When Done`; that is what you prove.
2. Get the app running for real. Dev server, production build, or whatever runtime the stack uses. Not a mock, not a dry run. **On a copy of the app's data, never the production data it points at** — verify is read-only on code, but nothing in that promise protects the data the running app reads and writes: a verify that exercises a `Check When Done` item can create, mutate, or delete a row, and on production data that is an accident with a checklist's permission behind it. Copy or re-seed the data first, point the app at the copy, and say in the report that you did. When the app has no persistent state worth copying, say that plainly instead — "no datastore; verify ran against in-memory state" is a complete answer, and silence is not.
3. For each `Check When Done` item: exercise it, and report pass or fail with what you actually observed. "Should work" is not a result; the observed behavior is. **Every item is run from a real terminal against the running app, never read and judged.** A `Check When Done` list is a set of commands someone promised would pass; reading the code and agreeing the item looks satisfied is exactly the failure mode the list exists to prevent, because a checklist read is green by construction and a checklist run is the only thing that can be red. For each item, the report carries the **command you ran and the result it printed** — the exit status, the output line, the row count, the rendered state — not a sentence about the code. An item that cannot be phrased as something runnable was never a check, and this skill says so in the report instead of signing off on it; an item that *is* runnable but was only read is an unverified claim, and step 6's gate ranks it no higher than a nit.
4. Also check the surfaces the spec names that no checklist item covers: a page that must render, a state the spec lists (loading, empty, error, success). A checklist can miss a surface; the spec's own sections cannot.
5. **Features with a `## Design Reference` must be verified in a real browser at every breakpoint the reference names** (desktop 1360, mobile 390, tablet 820 when the spec asks). A builder screenshot is a claim, not proof — the builder renders its own viewport once and cannot see what a real user sees: elements covered by fixed UI (a FAB overlapping the last list row), horizontal overflow that only appears at real viewport width, text clipped at 390px that looks fine in a cropped frame. Open the running app at each width, scroll the page, and confirm: no horizontal overflow (`scrollWidth <= clientWidth`), no content hidden behind fixed elements (scroll to bottom and check the last row is fully visible), every label readable. Also run `selcy-design`'s `check-design-artifact.py "<project-dir>" --feature <NN> --verify-live-css <ui-src-dir>` to verify live CSS/markup token parity against the approved prototype. Report what you observed per breakpoint, not "looks fine." **Screenshot one representative live frame per breakpoint (`design/<NN>-<slug>-live-desktop.png`, `design/<NN>-<slug>-live-mobile.png`) and include both prototype and live paths side by side in the report** — the mockups showed what was approved; the live screenshots prove what actually runs.
6. Report: passes, failures with observed versus expected behavior, and anything you had to exercise that the spec never specified. That last group is owed decisions, and it goes back to `/selcy-implement`'s gate.

**A deliberate red test is a report, not a repair.** A suite sometimes carries a test that is red on purpose — someone wrote it failing to record a known bug, a missing behavior, or a decision not yet made. When a `Check When Done` item asks for a green suite and the red is deliberate, "make it green" is the wrong move: the red is the information, and deleting the test or forcing it past failure destroys the record. Name the red test in the report, say what it records, and route it where it belongs — `/selcy-debt` for a pre-existing bug, `/selcy-grill` for a decision still owed — and say plainly that the green-suite item stays unsatisfied until the report is handled. This is not a failed check, and it is not a passed one; it is an unfinished one, and the engineer decides what happens to the report. A red test that no one placed on purpose is a failure exactly as step 3 says. Either way this skill's own rule holds: green tests do not close a feature, so one red test is never the whole verdict — but a deliberately red one is a claim about work still open, and verify reports it rather than resolving it.

Read only. Never fix, never edit, never commit. A failure points at `/selcy-debug` if it is a bug, or `/selcy-implement` if it is work the feature still owes. A failure in a surface this feature did not build is a pre-existing bug, not a regression: record it with `/selcy-debt` and keep this feature's verdict honest.

## review mode

1. Resolve the feature (or `milestone <slug>`), then get its diff: for a feature, uncommitted changes plus the commits since the feature went In Progress; for `milestone <slug>`, scope the primary diff to **production code and migrations first** (`git diff <base>..HEAD -- ':!test/**' ':!tests/**' ':!context/**'`) plus every completed feature spec, inspecting test files selectively under the Tests lens so large test suites never bloat or time out the review. **No git in this project** (a greenfield never `git init`-ed, a spike, a scratch build) → the diff does not exist, and you must not pretend otherwise: give the reviewer the **whole files the feature touched**, plus the spec and the standards files, and say in the report **"this is a whole-file review, not a diff review"** — a whole-file review cannot see what changed, so it also cannot see what the change broke, and that limitation belongs in the report next to the findings. This is the fallback Portability names; it is a real mode with a named weakness, not a silent degradation.
2. **Fan out by lens.** Spawn one reviewer per lens in [review-personas.md](references/review-personas.md): Standards, Spec, Security, Tests (Security and Tests only when the diff touches auth, input boundaries, money, data, or test files). Each runs on a different model than the one that wrote the code, on the cheapest tier that can read a diff, in a fresh context that sees only its own lens brief. Run them in parallel when the host can spawn subagents, otherwise as separate sequential passes, and say which in the report. Lens reviewers do not merge, re-rank, or de-duplicate each other; findings are kept under the lens that produced them and ranked once, in step 4. Give each reviewer the diff, the feature spec, the standards files, and — when the spec carries a `## Design Reference` — the design artifacts (`design/NN-*.md` + `-ref.html`) and the compliance note in `docs/CHECK.md`. Each returns findings; none writes anything.

   **When the artifacts are present, verifying the render against the reference frame is a required question, not a suggestion.** The design gate (`/selcy-design` Step 2 reference and anti-slop gates) is transparency-only: *the build is never blocked by that gate*, and a frame that drifted from its declared pattern becomes an owed decision rather than a stop. That is the correct behavior for the worker that made the frame — and it leaves this mode as the only place the drift gets enforced. So the reviewer does not merely *receive* the artifacts; it answers, with named files: **does the built render match the frame it was built from?** A screen whose spec named a bento-grid layout (declared in `design/NN-*.md` and present in `-ref.html`) but which the builder rendered as a stacked list is a finding, ranked by what the mismatch breaks, not by politeness. Verify mode step 5 carries the same duty at the breakpoint level; here the comparison is render-vs-frame, and a reviewer that takes the artifacts and says nothing about the comparison has not done this step — silence reads as agreement, and the two artifacts sitting unread in the prompt is exactly how drift reaches production.

   **When the artifacts are absent, say so instead of skipping.** A feature whose spec carries `## Design Reference` but whose `design/NN-*.md` is missing, or carries **`DECLINED — design skipped, no frame to compare against`** (`/selcy-design`'s declined mode), has no frame to compare against, and the review report must name that gap as a named weakness in the review — **"this feature has no design verification: no reference frame exists"** — not pass over it. A review that silently drops the comparison when the artifacts are absent produces a clean report for a feature whose render was never checked against anything; the engineer reading it cannot tell the difference between "compared and matched" and "never compared." The same holds for the compliance note in `docs/CHECK.md`: absent or empty is a fact to report, not a question to skip.

   **Read `context/debt.md` before writing findings.** The ledger is the bug
   record the loop already owns, and a review that has not read it writes
   findings about rows the ledger already settled — and worse, a nit about a
   bug that was fixed, which is a report that is wrong about code that is
   correct. So before ranking: for each row the ledger carries, check its
   `status` and its owning feature. A row that is **closed** is settled — a
   finding that restates it is not a finding, and one that claims the bug
   still lives is a claim contradicted by the ledger, ranked no higher than
   a nit and named as such. A row that is **open** and owned by this feature
   is context the review needs: the bug is known, so the finding's job is to
   say whether the feature's diff addressed it, not to discover it. A row
   that is **open** and owned by another feature is out of scope here:
   report it only as a pre-existing condition the diff did not touch, never
   as this feature's finding. A review that skips the ledger is exactly the
   report the stale-ledger finding above produces — and both halves, the
   writer that does not close and the reader that does not read, must be
   in place for the ledger to be a contract instead of a list.

**A static review must say it is static.** A reviewer that reads the diff without running the app is doing real work — half the findings a diff review produces are visible without ever starting a server — but it is not the same work as a review that ran the code, and the report must not let the two read alike. Either instruct the reviewer to exercise the feature's surfaces itself wherever the stack allows it (a CLI gets invoked, an endpoint gets called, a page gets loaded), or write plainly in the report: **this review was static — the code was read, not run**, so runtime failures (an import that resolves only in the dev server, a build-time constant that differs per environment, a dependency that is declared but not installed) were not in its reach. The engineer reading the report decides what to re-check with the app running; a report that leaves the boundary unnamed lets a static review pass as a full one.

**No subagent support on this client → desk review, read only, and the report names the weakness.** Same-model review is not a degraded review, it is a contradiction of the rule this mode exists on: a model reading its own output brings the blind spots that wrote it, so its "fresh eyes" finding is a finding the writer already declined to make. When the client cannot spawn a subagent, do not fall back to the main thread and call it a review. Either **decline review mode** with the reason stated and point the engineer at verify mode — which never needed a second model — or, if the engineer asks for it anyway, produce a **desk review, read only**: same checklist, findings labeled **same-model desk review, no fresh eyes** at the top of the report, so no reader mistakes the output for the review the never-list demands. A silently-same-model review is the worst outcome here, because it looks exactly like the real thing.
3. **Ask the reviewer the writer/reader question.** A diff review sees one author's half of every contract; the class of bug it misses is two functions in the same module that do not agree about the failure they both handle, because each diff looks consistent on its own. Two questions, both asked of the reviewer, both answered with named files:
   - **Do all writers and readers in this module agree about what failure looks like?** A writer produces an error shape the module's readers do not switch on — or a reader switches on a field no writer is required to produce. `context/error-handling.md` is the reference the reviewer compares both halves against: every writer in the module should produce the envelope it defines, and every reader should branch on a field it guarantees. Name the writer, name the reader, name the field they disagree on.
   - **Do they agree about the location too?** When a function in this diff writes a path and another module reads it, do both halves resolve against the same base? A write resolved against the writer's working directory and a read resolved against the reader's is the silent two-data-file bug: each half is correct alone, and the pair is wrong together. Name the write site and the read site.
   A reviewer that answers neither question is a review that saw the diff and missed the module. Both answers belong in the ranked findings, not in a separate section the engineer might skim past.
4. Rank what comes back by severity: blocks close, should fix before close, nit. **Run the Lean check alongside it** (below). Drop findings that contradict a standards file the code correctly follows; the standards file is the contract, not the reviewer's taste.
5. **Verify every blocks-close finding yourself before writing it.** The reviewer is a briefed subagent; its findings are **claims**, and a plausible-sounding claim that reaches the report as blocks-close is a hallucination with a checklist's authority behind it. So for each finding ranked blocks close — and only those, because they are the ones an engineer acts on before closing the feature — run the probe the finding implies: the file and line it names are read and what the code actually does there is compared with what the finding says it does. A claim that survives the probe is now a **verified finding, observed**; a claim that does not is reported as **reviewer claim, not reproduced** — named as unverified, demoted to no higher than a nit, and never counted among the blocks-close set. The reviewer does not see this pass and is not asked to redo it: this is the writer's check on its own report, the same duty the "grep is not a finding" rule serves on the reviewer's side. A report that ships a blocks-close claim no one ran a probe on has not done this step, and silence here reads exactly the same as verification — which is how a fabricated finding reaches production with a clean report behind it.
6. Write the ranked findings to `context/.reviews/<feature>.md` (or `context/.reviews/milestone-<slug>.md` in milestone scope) with a metadata line **`Reviewer-Model: <model-id>`** at the top (checked mechanically by `verify-gate.py` against `build:` in `## Models` so same-model reviews cannot slip past unflagged) **and a debug-log hook for every blocks-close finding**, and report them in plain language. A review that found a blocking bug and handed it nowhere leaves the bug discoverable only by someone opening the review file: `/selcy-debug` is not told the review exists, and the bug's first hypothesis is never formed until a separate run happens. So each blocks-close finding gets a `context/debug-log.md` entry (creating the file if it is the first) recording the review that found it, the file and line, and either the hypothesis the review offers or **"hypothesis not yet formed — see `.reviews/<feature>.md`** — a bug whose symptom is known and whose hypothesis is unformed is exactly what `/selcy-debug` exists to continue, and a debug-log entry that says that honestly is the handoff. This is a hook, not a DEBUG-1 entry: this skill does not investigate, does not reject hypotheses, and does not write the hypothesis's rivals; it records that a reviewer named a bug and where to read it. A review report with no debug-log hooks for its blocking findings is a report whose bugs sit unread until someone happens to run `/selcy-debug` on the same symptom.

7. **Answer the standing Definition of Done.** Read `## Definition of Done` in `context/testing-standards.md`. In the same review file, write a `## Definition of Done` section with one line per item, copied verbatim and answered `- [x] <item>` (with the evidence you observed: command, file, or test name) or `- [n/a: <reason>] <item>`. An item you could not check stays `- [ ] <item>` and is named in the report as unverified. `verify-gate.py --mode post-build` (and `milestone-git.py finish` with `--review-scope milestone`) fails when standards carry checklist items and the review leaves any `- [ ]` unanswered or has no such section. This is the standing bar, not the feature's own `Check When Done`: a feature can pass its checklist and still fail the standing bar.

**The Lean check — every extra line is read, tested, and fixed later.** Review the diff for code that should not exist or should be smaller. For each candidate, name the concrete case and the smallest fix that works — and prefer fixes that delete code; never propose layers, frameworks, or config the problem does not need:

- **delete**: dead code, unused options, speculative features the spec never named
- **reuse**: the repo already has this helper — name the path
- **stdlib/native**: the standard library or the platform already does it; a new dependency for a few lines
- **yagni**: an abstraction with one implementation, config nobody sets
- **merge**: near-copies that must change together
- **split**: one function doing several unrelated jobs. Split by job, never by line count, and never into helpers that exist only to make a function look shorter — those are not simplicity, they are the same complexity with more files.

A `shortcut:` comment that names its ceiling and upgrade trigger is a **decision, not a finding** — the builder recorded it deliberately. But a shortcut whose expected load has already crossed the ceiling it names is a finding: the deferral expired and nobody acted on it.

Rank Lean findings as **should fix** when the code will be touched again (duplication that must change together, an abstraction with one implementation) and as **nit** when it is dead weight with no near-term cost.

A finding that reveals a real standards violation goes to `/selcy-implement` to fix. A finding that reveals the standards file itself is wrong is an owed decision: report it, do not edit the standards file here.

**A grep is not a finding.** When you check code by pattern — `grep`, `rg`, a custom
regex — the match is a *candidate*, never a verdict. Bare greps produce the classic
false positive: a gate looking for `device_hash|hidden_reason` fires four times, all
four in a documentation comment explaining *why* those fields are excluded — the gate
calls it a violation, the engineer loses an hour. Two rules:

1. **Strip comments before matching.** Run the source through a comment stripper
   (or match with a parser-aware tool) so documentation cannot trigger a code rule.
   If the stack has no stripper handy, drop the matches that fall inside comment
   regions — but do it mechanically (line position against lexer state), not by
   eyeballing the match and deciding it "looks like a comment."
2. **A match is evidence, not a conclusion.** Read the matched region before
   reporting it. A finding whose entire basis is "the pattern matched" is a finding
   that has not been verified; say what the code actually does in the matched region,
   or drop the finding.

The same rule applies to verify mode: any `Check When Done` item you prove with a
pattern match must show the stripped match and the surrounding code, not the raw
grep count.

**Every finding must carry an observation.** The report this skill writes is the
evidence the engineer closes a feature on, so a finding with no observation is not
a weaker finding — it is a claim with the same weight and none of the proof. Before
the ranked findings are written, check each one mechanically:

- Each review finding names the file **and the behavior it observed**, not the
  pattern it matched ("the loop mutates `counts` while iterating it, so the last
  entry is skipped" — not "suspicious iteration").
- Each verify result states what actually happened when the app ran, in the app's
  own terms ("the form submitted and the row appeared in the list" — not "works"),
  as verify step 3 already requires.
- A grep-derived finding shows the stripped match and the surrounding code, as the
  rule above requires — a raw match count is not a finding.
- A finding that restates a standards file's rule without naming the code that
  violates it is a style opinion wearing a contract's clothes; drop it or point at
  the code.

**Ask once, ask twice, then report.** A finding with no observation goes back to
the reviewer — or back to the verify step — for substantiation, **max 2 rounds**.
What is still unsubstantiated after 2 rounds is reported as an **unverified claim**:
ranked no higher than a nit, named as unverified, and never counted among the
blocks-close findings. This skill's verdict is never blocked by its own gate; the
report simply separates what was observed from what was asserted, and the engineer
reads the difference — because a close decided on an unverified claim is a close
that will be reopened by a user.

## security mode

1. Run the deterministic scanner first (works offline with `--skip-dep-audit`, never prints raw secrets):
   ```bash
   python3 <skill-dir>/scripts/security-scan.py "<project-dir>" --write-check-md docs/CHECK.md
   ```
2. Treat any detected secret or tracked `.env` file as **blocks close** immediately. For dependency vulnerabilities at or above `--fail-on high`, upgrade if introduced by this feature or record a row in `context/debt.md` via `/selcy-debt`.
3. Follow [references/threat-model.md](references/threat-model.md): if the feature touches auth, authorization, personal data (PII), payments/money, file uploads, or webhooks, fill the one-page STRIDE table in `docs/CHECK.md` naming concrete code controls or routing unmitigated gaps. Otherwise write one `n/a` line naming the reason.

## What this skill never does

- Never edits code, in either mode.
- Never marks a feature Completed; that is `/selcy-implement`'s, on the evidence this skill provides.
- Never guesses a mode.
- Never reviews on the same model that wrote the code — not as a fallback, not when the client has no subagents. Same-model review is **declined** or labeled **desk review, read only** with the weakness named in the report.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "The code clearly implements the checklist item — no need to start the app." | Reading code proves nothing about runtime behavior. `verify` mode runs every `Check When Done` command against the real app on copied data. |
| "No subagent is available, so I'll just review my own code and call it a review." | Same-model review shares the builder's blind spots. Decline review mode or label the report `same-model desk review, no fresh eyes`. |
| "The reviewer flagged a `blocks close` bug; I'll copy it straight to the report." | Reviewer findings are unverified claims until probed against real files/lines. Unreproduced claims demote to `nit` (`reviewer claim, not reproduced`). |
| "The feature passed its `Check When Done`, so `## Definition of Done` is redundant." | `Check When Done` tests *this feature*; `Definition of Done` enforces the project's standing bar and is checked mechanically by `verify-gate.py`. |

## Red Flags

- Running `verify` against live production data instead of a copy/re-seed.
- Mixing lens reviewers into one prompt or letting reviewers edit files.
- Shipping a `review` file missing `## Definition of Done` answers, missing `debug-log.md` hooks for `blocks close` items, or skipping `security-scan.py` on auth/PII/money diffs.

## Verification

- [ ] Mode (`verify`, `review`, `security`, or `both`) was named explicitly by the user (never guessed).
- [ ] Every `verify` verdict quotes an executed command and observed output; UI features checked at all reference breakpoints.
- [ ] `review` fanned out lenses on a distinct model, verified every `blocks close` claim with a probe, added `debug-log.md` hooks, and answered every `## Definition of Done` item.
- [ ] `security` ran `scripts/security-scan.py` (with `<REDACTED>` output) and recorded STRIDE evidence or `n/a (<reason>)` in `docs/CHECK.md`.

## Portability

Any Agent Skills client on macOS, Linux, Windows. `git` is the only required CLI — **on projects that have it**. A project with no repository is a first-class case, not an error: review mode falls back to a whole-file review (step 1 names the limitation in the report), and verify mode never needed git, because it runs the real app. A skill that silently assumes git produces either a collapsed error or an invented diff on the projects that lack it; the fallbacks above are named so neither happens. Other shell snippets are POSIX reference; use your agent's cross platform file, process, and browser tools. No subagent support produces a desk review, read only, with the same-model limitation named in the report (step 2 names the two options); it is never an unmarked inline review by the main thread.
