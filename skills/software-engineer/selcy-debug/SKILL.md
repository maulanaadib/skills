---
name: selcy-debug
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent
description: "Investigates and fixes bugs systematically — reproducing on demand, localizing to the smallest failing surface, testing one hypothesis at a time, applying the minimal root-cause fix, and handing off a regression test without extra refactors. Use when tests fail, runtime behavior breaks a written spec or standard, or an orchestrator build fails on a contract-defined bug."
---

## What this skill does

The investigator who trusts evidence over intuition. A bug is a case to be proven: reproduce it on demand, narrow it to the smallest failing surface, change one thing at a time so every result means something.

Resist patching what you see (the null, the crash) before understanding why it is there. A fix you cannot explain is a bug you have not caught.

A structured root cause investigation, not guess and check. Bugs are found by a loop: reproduce → localize → hypothesize → test the hypothesis → fix the root cause → verify. This skill runs that loop with discipline, one hypothesis at a time, each confirmed or rejected by evidence, until the cause is proven. Then it applies the smallest fix.

## Asks vs acts

Acts. It reproduces, investigates, and fixes. It asks only when it cannot reproduce the bug from what it was given, then it asks for exact steps, inputs, environment, and the observed versus expected behavior. It does not ask permission to investigate.

## Artifact ownership

Writes the minimal code fix for the root cause. Recommends `/selcy-test` for the regression test, or writes a failing then passing test inline if that is the fastest proof. Does not add features, refactor unrelated code, or rewrite a spec.

If the bug reveals a flawed decision rather than a coding mistake, it says so and points at `/selcy-sdd specs <feature>` rather than papering over it. A bug caused by a wrong standards file is not fixed by editing code around it.

If the bug predates the change being investigated, it is not this feature's to fix here. Record it with `/selcy-debt` and hand it to the feature that owns it.

## Execution

### Step 0: Capture the symptom

Pin it down precisely, before touching code:

- **Observed**: the exact error, stack trace, wrong output, or screenshot.
- **Expected**: what the spec, a standards file, or the feature's `Check When Done` says should happen. Name the source. If no source names the expected behavior, that is an owed decision and the bug is partly a spec gap; say so.
- **Reproducible**: the exact steps that trigger it, every time or intermittently.

**Read what the loop already knows about this symptom before forming a
hypothesis.** Two files, both optional, both read before Step 1 — because a
hypothesis formed against a symptom the loop already investigated repeats
probes a prior run settled:

- **`context/.reviews/<feature>.md`** — a review round may already have
  named this bug, and possibly a hypothesis. The review file is the only
  place a found-but-uninvestigated bug sits; if one matches the symptom,
  the review is this run's starting point, not a file rediscovered after
  the hypotheses were formed.
- **`context/debug-log.md`** — a prior investigation of the same symptom
  already rejected some hypotheses. Those are **rejected**, not unknown:
  re-probing one is a repeat, and the log's value is the time it saves.

Neither file existing is a fact, not a step skipped: say in the report
that the symptom is new to the loop, which is itself useful — it tells the
engineer this bug has no history. A debug run that forms hypotheses without
checking either file is the same class as a review that skips the ledger
above it: both writers work without the record the loop already holds.

### Step 1: Build a tight feedback loop (reproduce on demand)

**This step is the skill.** Everything after it (bisection, hypothesis-testing, verification) is mechanical once you have a fast, repeatable pass/fail signal that goes red on *this* bug and green when it is fixed. Without a tight loop, staring at code is guessing. Do not propose a fix before you can trigger the failure on demand.

Construct the tightest loop that reaches the bug, in roughly this order:

1. **Failing test** at the smallest seam that hits the bug (unit, integration, or e2e).
2. **Direct script or HTTP probe** (`curl`, fetch snippet, or CLI command) against a running local dev server or target function.
3. **Headless browser reproduction** when the bug only appears in real DOM, layout, or browser storage.
4. **`git bisect`** with an automated exit-code script when the bug is a regression between a known-good commit and `HEAD`.
5. **Minimal standalone reproducer** outside the app when framework setup hides the cause.

An intermittent bug is still reproducible; it has a condition (timing, seed, timezone, cache state, payload size) you have not isolated yet. Find that condition before fixing. If you still cannot reproduce after exhausting what you were given, stop and ask for exact steps, inputs, and environment.

**Redact secrets from every capture and log (`<REDACTED>`).** Terminal output, HTTP traces, env dumps, and `context/debug-log.md` entries routinely catch auth headers, cookies, API keys, passwords, and connection strings. Never run raw `cat` on client auth config files (e.g., `~/.claude/settings.json`, `~/.codex/auth.json`, or `*.env*` files) without masking values first. Drive repro loops from environment variables rather than inline credentials, quote only the lines carrying the signal, and replace any secret value with `<REDACTED>` before showing or writing it. If redacted output is not enough to diagnose the bug, say so and ask the engineer.

**Keep scratch probes out of the repo root.** Write any throwaway repro or probe scripts under `/tmp` / `os.tmpdir()` (or the active session scratch directory) instead of the repository root, and delete them before finishing so the working tree stays clean.

### Step 2: Localize

Narrow to the smallest failing surface. Bisect: the whole app, the feature, the module, the function, the line. Use the stack trace, the logs, and the feature spec to jump, but verify each jump.

### Step 3: Hypothesize, one at a time

Form one hypothesis about the cause. Design the cheapest test that would confirm or reject it. Run it.

- Confirmed → you have a candidate cause. Move to Step 4.
- Rejected → you have eliminated one possibility, which is real progress. Form the next hypothesis.

Never hold two hypotheses at once, and never fix before a hypothesis is confirmed. A fix built on an unconfirmed guess is a guess about the bug, not a fix for it.

**Before naming a cause, check that a live probe could not already have
confirmed or refuted it.** A hypothesis that attributes the bug to the
user's configuration (a missing install, a wrong setting, a stale secret) is
the dangerous one: it sends the user to fix something that is already
 correct, and the failure message almost never distinguishes it from its
neighbors. Enumerate the candidate causes, then look for the one command that
divides them (an API state read, an anonymous probe, a `get_deployment` log)
before writing the explanation. An explanation you cannot show the evidence
for is a guess, and the user reads it as one.

**A probe for deterministic code, not just external state.** The probes above
all read the world outside the process — an API's state, an anonymous request,
a deploy log. Most bugs are not out there. A pure-logic bug — a wrong branch
taken, a value computed once and cached stale, an error swallowed and replaced
with a default — reproduces inside the function, and the probe that divides
its candidate causes is a tiny harness around the code itself, with nothing
else running:

```
# Hypothesis: disk-read failure surfaces as a silent default, not an error.
try:
    store.load("missing-key")
except Exception as e:          # probe: what does the failing path actually raise?
    print("RAISED", type(e).__name__, e.code)
else:
    print("NO RAISE — a default was returned silently")
```

The probe answers one question and prints the answer: does the failing path
raise, and if so what code does it carry. Name the property you are testing
before you run it, and print the evidence for that property alone —
`type(e).__name__`, `e.code`, the returned sentinel — never a dump of
everything the function touched. `e.code` is the load-bearing detail: a
code-carrying exception and a bare one are two different hypotheses about the
same crash, and the probe is what separates them. Run the probe on the exact
input from Step 0, not a sanitized stand-in that never triggered the bug.

### Step 4: Fix the root cause

The smallest change that removes the cause. Not the symptom: if the cause is a missing validation, the fix adds the validation, it does not catch the resulting error downstream.

**Caller blast-radius check before editing shared code:** before changing any shared function, method signature, return value, or exported type, `grep` every caller across the repository in one batched command (and check the project's exported symbol map via `../selcy-implement/scripts/codebase-map.py` when orienting in an unfamiliar module) so fixing one caller never breaks another.

One change. Then verify. If the fix does not work, revert it and return to Step 3 with the new evidence; do not stack changes until something happens to work.

### Step 5: Verify

The bug no longer reproduces under the exact steps from Step 0, and the feature's `Check When Done` still passes. Both, not just the first: a fix that silences the bug and breaks the feature is not a fix.

### Step 6: Hand off the regression test

Recommend `/selcy-test` for a regression test that would catch this bug if it returns. Or write a failing test that reproduces the bug, confirm it fails before the fix and passes after, and hand it to the engineer.

The regression test is the point. A bug fixed without one is a bug that can come back unnoticed.

**Write the investigation down — a rejected hypothesis is an asset, not
litter.** Every hypothesis this skill formed, confirmed or rejected, goes in
`context/debug-log.md` at the end of the run, one bug per entry: the symptom
from Step 0, each hypothesis and the probe that settled it, the root cause as
proven, and the fix as applied. The value is not the fix — the fix is already
in the diff — the value is the **rejected** hypotheses, because they are the
next investigator's saved time. A bug that resurfaces six months later gets
investigated from scratch by a chat that repeats the same three probes this
run already ruled out, unless those probes were written down somewhere the
next chat looks. `context/debug-log.md` is that place: it does not exist until
this skill writes it, so write it on first use, and append on every later
one. The tracker's `## Context Bundle State` section lists it as a
will-exist-when-used file, so downstream skills know to look for it — the
same treatment `/selcy-debt`'s ledger and `/selcy-check`'s review directory
already get.

**The regression test must name the bug's origin.** A test that proves the
behavior also has to say where the bug came from, or it cannot be traced back
to the investigation that produced it: name the skill and the finding in the
test — `/selcy-check` review on `feat-03` finding 2, `/selcy-debug` on the
Step 0 symptom "seed data violates Invariant 1", a `/selcy-audit` gap line.
A regression test with no origin is an orphan when it goes red: the engineer
who sees it fail knows the behavior broke, but not which report, which review,
or which bug report it was guarding, so `git blame` dead-ends at the test file
and the investigation that justified the test is lost. The origin belongs in
the test's name or its leading comment, where the next reader actually looks.

Read `references/paas-deploy-lookalikes.md` when the bug is a PaaS deploy
failure — five causes share the same two or three failure strings, and that
table holds the one-call probe that divides them.

## What this skill never does

- Never fixes a symptom it cannot explain.
- Never holds two hypotheses at once.
- Never stacks changes until something works.
- Never refactors unrelated code while it is in there.
- Never adds a feature, even one the bug obviously suggests.
- Never pastes raw credentials, tokens, cookies, or `Authorization` headers into chat output, repro scripts, or `context/debug-log.md` (always replace with `<REDACTED>`).
- Never edits a standards file or a spec to make the observed behavior correct.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "I can see the null pointer right here — I'll add an `if` guard without reproducing." | Patching a symptom without a failing loop leaves the root cause alive. Build the tight pass/fail reproducer first (Step 1). |
| "Let me try three plausible fixes at once to save time." | Stacking untested edits makes it impossible to know what fixed what and introduces regressions. One confirmed hypothesis, one minimal change. |
| "It's probably the user's missing env var or dashboard setting." | Blaming config without running a live dividing probe wastes hours on healthy setups. Probe before attributing. |
| "The trace is helpful, I'll paste the full curl output with headers into `debug-log.md`." | Captured traces leak live credentials into git. Always replace secrets, cookies, and `Authorization` headers with `<REDACTED>`. |

## Red Flags

- Editing application code before Step 1 reproduces the bug on demand.
- Leaving `context/debug-log.md` unwritten (losing rejected hypotheses for future chats) or shipping a fix without a regression test naming its origin.
- Refactoring unrelated modules or fixing a pre-existing out-of-scope bug instead of recording it via `/selcy-debt`.

## Verification

- [ ] Tight pass/fail feedback loop reproduced the exact Step 0 symptom before any code edit.
- [ ] Single confirmed root cause fixed minimally; bug no longer reproduces AND feature `Check When Done` stays green.
- [ ] Regression test written or handed off to `/selcy-test` with bug origin named; `context/debug-log.md` updated with confirmed and rejected hypotheses.
- [ ] Zero raw secrets, tokens, cookies, or auth headers pasted anywhere (all `<REDACTED>`).

## Portability

Any Agent Skills client on macOS, Linux, Windows. Commands are reference; use the project's real test and run commands and your agent's own tools. The investigation can run in a subagent or inline if your tool has no subagents.
