---
name: selcy-test
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent, AskUserQuestion
description: "Writes a targeted test suite for a feature from context/testing-standards.md, scoping automatically from uncommitted changes or the feature's committed range (feat-<NN> tag or commits since In Progress) and classifying files by testing strategy. Use after /selcy-implement builds a feature, when adding regression coverage before a blast-radius change, or in an independent test session."
---

## What this skill does

A senior test engineer writing the suite the code deserves. Test what a caller relies on and what would actually break someone, not lines for a coverage number.

Target: the code this feature changed. In the selcy loop the builder has usually committed by the time the test stage runs, so the scope is the feature's committed range — its `feat-<NN>` tag, falling back to the range since it went In Progress (Step 2). Each changed file is classified (pure logic, component, API route, page or flow) and tested with the right strategy. The main thread writes the tests itself; a read only scout may do the heavy file reading for a large set.

It reads `context/testing-standards.md` first, because that file already decided what this project must test first (anything doing money, auth, or permissions), which runners to use, and what done means. It does not rederive those choices per feature.

Does not write application code. Does not update the context files (`/selcy-sync` owns that).

## Asks vs acts

- Acts without asking when `test-preferences.json` exists, the tool is installed, and uncommitted source files exist: straight to writing.
- Always asks one thing every run, even with prefs: run the suite after writing, or hand back manual instructions. Per run choice, never saved.
- Otherwise asks only when: no `test-preferences.json` (framework, and E2E addon only if pages or flows changed); a chosen tool is not installed (confirm first); no scope window at all — neither uncommitted changes nor a committed range (Step 2); more than 15 files.
- No scope question. Git defines the scope: uncommitted changes when there are any, else the feature's committed range — and on a project with no git, Window 3's filesystem scope, never a question.

## Artifact ownership

- Test files (`*.test.ts`, `*.spec.ts`, `test_*.py`, `*_test.go`, and so on), created by this skill.
- `test-preferences.json` at the project root, created and maintained by this skill.

## Execution

### Step 1: Load the testing contract

Read `context/testing-standards.md`. It holds the project's test pyramid, the runners, and what must be tested first. If it says money, auth, and permissions ship with tests in the same feature, then a feature touching any of those without tests is a finding, not a style choice.

No `context/` bundle → skip this step and ask the framework, same as any project. The skill works without the bundle; it just works better with it.

### Step 2: Determine scope from git

Two windows, in order. Uncommitted first, because that is the honest scope when the build is still open; the committed range when it is not.

**Window 1 — uncommitted.** Changed but uncommitted files. Cross platform:

```
git diff --name-only --diff-filter=ACMR HEAD
git ls-files --others --exclude-standard
```

Non-empty → that is the scope. Empty → **not** "nothing to test"; go to Window 2. Do not ask a scope question when git can answer it.

**Window 2 — the feature's committed range.** The tree is clean because
`/selcy-implement` commits when it finishes (its `## Commit and Push` step),
so by the time a test stage runs there is nothing uncommitted — in the selcy
loop that is the *normal* case, not an edge case. The work is real, it is
just already committed. Take it, in this order:

1. The feature's tag: `git diff --name-only --diff-filter=ACMR
   feat-<NN>^..feat-<NN>` (or `cp<NN>` / whatever tag scheme the project
   used). This is why the builder tags every feature — the tag names the
   checkpoint, and the diff across it is the feature. When the tag exists,
   use it and stop here.
2. No tag → the range from the previous feature's tag to HEAD.
3. No tag at all → the commits since the feature went In Progress, per
   `context/progress-tracker.md`.

When you fall back, **say which window you used and why** in the report, so
the engineer can see the suite was scoped from the committed range and not
from a silently widened net. This fallback exists because a tester that
stops at "no uncommitted changes" is a tester that never runs in a loop
where the builder commits — and a test stage that never runs is a feature
that ships on the builder's word alone.

**Window 3 — no git at all.** A project that was never `git init`-ed (a greenfield seeded with `Hosting: local only` and no repo, a scratch build, a spike) has neither uncommitted changes nor a committed range, because there is no git to define either. `git status` failing is not the skill ending and not an empty scope — it is the signal for this window. **The scope is every file the feature created or modified since it went In Progress, taken from the filesystem instead of the index**: read `context/progress-tracker.md` for the feature's start point, then take the files the spec's `## Implementation` names plus every file under the project's source directories newer than that start point (mtime, compared against the tracker's In Progress timestamp — brittle, so cross-check against `## Named services and surfaces`). **If the tracker's In Progress row carries no timestamp, that is a named gap, not a silent fallback**: say so in the report and **ask for the stamp via `/selcy-implement` Step 5** rather than quietly falling back to the spec's `## Implementation` as the start point — the spec's list is the feature's claim about itself, so a suite scoped from it will confidently skip anything the spec forgot to name, and on a no-git project there is no second source to catch the omission. The fallback is allowed when the engineer has no timestamp to give (a feature that went In Progress before this contract existed), but it is **reported as the weaker instrument and named in the report**, never absorbed silently. **Say which window you used and why**, and why the window is weaker: a filesystem window cannot see a file the feature edited and then reverted, and it cannot see a file the feature touched that the spec does not name, so the suite's scope is the spec's claim about itself, not the repo's record. That limitation belongs in the report, because a suite scoped from the spec will confidently skip anything the spec forgot to mention — and on a project with no git there is no second source to catch the omission.

More than 15 files → ask whether to scope to the feature's own area (recommended) or take the whole set.

### Step 3: Classify and pick a strategy per file

Read each changed file and classify it:

- **Pure logic** (utils, calculations, formatters, money and timezone helpers): unit tests, and the edge cases are the point here. Zero, negative, boundary, rounding, overflow, timezone boundaries.
- **Component** (UI): render it, assert on what it renders and its states (loading, empty, error, success), and keyboard interaction where the component owns any.
- **API route or server action**: call it, assert the response shape `context/error-handling.md` defines, and cover the error categories it lists.
- **Page or flow**: an E2E or integration test of the whole path, and this is the only place an E2E runner earns its cost.

Refuse to write tests that lock in scaffolding the feature was never meant to make real. A test that asserts a placeholder renders is a test that will be deleted.

### Step 4: Trace to the spec

If the feature has a spec in `context/feature-specs/`, trace each test to a `## Check When Done` item or to a standards file requirement. A test with no traceable source is either scope creep or a sign the spec missed something; say which.

### Step 5: Write

Write the tests next to the code, following the project's existing test layout. If there is no layout yet, put unit tests beside their source and integration tests in a top level `tests/` or `e2e/` directory, and say what you chose.

### Step 6: Run or hand off

Run the suite, or hand back the exact commands. If it runs and anything is red, that is a finding for `/selcy-implement`, not a thing to fix here: this skill writes tests, it does not fix the code they cover. If the red is in code this feature did not touch, it is pre-existing: record it with `/selcy-debt` and keep this feature's suite honest about what it proved.

## E2E isolation: two leaks that look like flaky tests

Both produce the signature **"test passes when its file runs alone, fails in the full suite"**, and both have nothing to do with the code under test. Check them before believing a test is flaky. Depth and recipes: `references/e2e-stub-backend.md`.

### The build env leak

A test that stubs a backend by intercepting a *fictitious* domain (`page.route('https://stub-project.supabase.co/**')`) only works if the built app actually points at that domain. Vite bakes `.env.local` into the production bundle at build time — and `.env.local` is where the developer's real backend URL lives. Once the real URL is in `dist`, the app calls it instead of the stub domain, the route handler never fires, and the test hits a real, usually empty backend.

**Rule: a build made for E2E must not inherit the developer's `.env.local`.** Bake the stub/empty env at build time (pass the env vars explicitly to the build command, or build from a clean env). Runtime overrides (`window.__SMH_ENV__`) cannot save you here — the app's real backend URL is already baked in, so there is no runtime override for "the app is talking to the wrong host".

### The service worker leak

A PWA service worker intercepts fetches issued by the page, and **requests handled by the SW are not interceptable by `page.route`** — Playwright routes see the page's network layer, but the SW's own outgoing request bypasses them. Any spec that stubs a backend through `page.route` will silently leak the stub request to the real network (typically failing on DNS for the fictitious domain) whenever the SW is registered and active in that context.

**Rule: any spec that stubs a backend or CDN via `page.route` must disable the SW for that spec with `test.use({ serviceWorkers: 'block' })`.** PWA behavior itself is tested separately in the specs that actually exercise offline caching. This is not a workaround — the SW precache is the correct production behavior; the *test* is what has to opt out.

## Quality: TDD and seams

A suite is only as good as the discipline behind it. Five rules decide whether the tests
you wrote are evidence or allocation.

### RED, then GREEN — mandatory

Write the failing test first, run it, **see it fail for the reason you predicted**, then
write the code that makes it pass, and watch it go **RED** → **GREEN** in that order. Not
for the ceremony: a test written after the implementation cannot tell you the
implementation is wrong, only that it is what it is.
A test that has never been red has never tested anything — it is a post hoc description
with an assert statement. Reading the failure matters as much as seeing it: if the test
fails for a *different* reason than the behavior you meant to specify, the test specifies
something you did not intend, and the code you are about to write will pass it for the
wrong reason.

The one exception is a regression test for a bug already found — there the bug is the red,
and the test is written against code that demonstrably has it. Everywhere else: red first,
always.

### Three anti-patterns that produce passing, worthless suites

- **Implementation-coupled tests.** The test reaches into internals the behavior does not
  depend on — a private function, a specific call order, a mock's invocation count — and
  the suite goes red on every refactor that changes *how* the code works while nothing a
  user observes changed. Signature: the test fails on a change no caller would notice. Fix:
  test through the public surface, assert on what a caller observes, delete the assertions
  about mechanism. A mock that must be recounted on every edit is a mock testing the wrong
  thing.
- **Tautological tests.** The test asserts what the code just did, so it cannot fail by
  construction: the same expression on both sides of the assertion, or the test sets up
  state, calls the code, then asserts the state is what it set. Signature: no input exists
  for which the test could fail. Fix: vary the input — a boundary, a negative, an empty —
  and write the expected value by hand, never by copying it from the code under test. If
  you cannot predict the expected value without running the code, the behavior is not
  specified yet, and that is a spec question (`/selcy-sdd`), not a test.
- **Horizontal slicing.** The feature is cut by layer instead of by behavior — a suite for
  the model, one for the view, one for the controller, none exercising the behavior the
  feature actually promised — so every layer is green and the feature is broken. Signature:
  all suites green, the bug still ships. Fix: name the behavior first (the spec's `## Goal`
  and `## Check When Done` already did) and test at least one slice top to bottom through
  it; layer suites belong around behaviors, not instead of them.

### Refactoring is not part of this loop

Refactor in its own pass, never while the feature is being built. Mixed together, the
build changes behavior and structure at the same time, so a red test cannot say whether
the behavior broke or the structure moved — the failure has two possible causes and
neither is named. Build the behavior, let the suite prove it, then decide separately
whether the structure deserves a change. A refactor this skill noticed while writing tests
is a `/selcy-debt` row, not a detour.

### Test at pre-agreed seams — never at an invented one

A seam is a boundary the project agreed to specify and test at: an API contract, a
module's public surface, a CLI's flags. **Test only at seams the project agreed to**, and
when a new seam is needed, agree on it out loud before writing the test against it, and
say so in the report so the engineer can confirm or redirect. A test at a seam nobody
confirmed does not test behavior; it freezes whatever the code happened to do at a
boundary nobody promised to hold, and it goes red the moment that boundary moves
legitimately. When the seam was never agreed, the test is a **finding** — the suite grew
without a contract — not a test to keep.

### The money gate — mechanical, never optional

Before the suite is called done, check every money field the feature touches against the
project's invariants (`architecture-context.md` `## Invariants`, a spec's numbered
invariant). This is not a test you hope the engineer thought to write: **for each money
field, mechanically verify the type and the threshold the invariant names.**

- **Type.** An invariant that says money is a number is violated by `amount: "25000"` —
  a string that quacks numeric, serializes identically in JSON, and silently passes any
  test that asserts on the printed value. The violation is invisible until two amounts
  concatenate instead of adding. Assert on the type at the boundary, not at the print.
- **Threshold.** An invariant that names a ceiling (max per transaction, per day, per
  account) needs an explicit over-limit assertion, because the happy path never exercises
  it and no integration test stumbles onto it.

A money field with no invariant to check against is an **owed decision**, not a testing
gap: say so and route it to `/selcy-grill` rather than inventing a clamp. This gate exists
because the failure mode is not "a test is missing" — it is *the suite is green and the
invariant is violated at the same time*: the string amounts add without error, and the
threshold was never a boundary the code knew about.

### Isolation leaks — and the placebo gate

Three leak classes, and all three produce a suite that **passes while testing nothing**:

- **Process.** The suite depends on external state — a background daemon, an env var
  another test left set, a port another suite bound. Parallel runs flip green to red at
  random. Fix: each test owns its process state and restores it, or the suite declares
  itself order-dependent loudly.
- **Network.** The suite calls a real endpoint no test stubbed — a health check, a
  telemetry ping, a font fetch. Green locally; on a sterile CI it fails, or worse,
  silently succeeds because a real service answered. Fix: block the network in the
  runner, or stub at the seam the app actually calls (the two E2E leaks above are the
  browser-specific versions of this).
- **Filesystem.** The suite depends on the machine's layout — an absolute path, a file a
  previous run left behind, a directory the test never created — or **mutates tracked
  production files under `src/` or `public/` in-place** (even with an `after()` restore
  hook). Parallel test runners (`node --test`, `vitest`, `pytest -n`) race on live source
  files and aborting mid-run corrupts the repository. Fix: every test creates and cleans
  its own isolated temp directory and injects `DB_PATH` / fixture directory parameters
  rather than overwriting tracked app files.

**The placebo gate is worse than no gate.** An isolation mechanism that asserts a
property the code does not actually have changes nothing at runtime, fails to fail when
the leak returns, and reads as proof the concern was handled. The shape, from a real
greenfield run: a global queue function installed so test runs would serialize, reviewed
as a real gate, whose body was an identity wrapper — every test that "relied" on it was
testing a no-op that never serialized anything. When you write an isolation mechanism, or
inherit one, **probe it**: break the property it guarantees (run two suites concurrently
that race the same resource, delete the file the test expects, unset the env var) and
confirm the test goes red. A gate that cannot be made to fail is not a gate — delete it,
and say why in the report, because a removed placebo is a found bug, not a lost test.

## What this skill never does

- Never fixes application code. A red test is a report, not a repair.
- Never writes a test that asserts scaffolding or placeholder behavior.
- Never rewrites `testing-standards.md` to match what it happened to write.
- Never asks a scope question; the scope comes from the repo — uncommitted changes, else the feature's committed range — or, on a project with no git, from Window 3's filesystem scope.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "I'll ask the engineer which files to test so I don't miss anything." | Scope comes mechanically from git (Window 1 uncommitted → Window 2 committed range) or Window 3 filesystem mtime — never ask a scope question. |
| "A test failed because of a bug in app code — I'll fix the app code quickly so the suite is green." | Fixing application code inside `/selcy-test` hides defects and violates read-only separation. Report red tests and route to `/selcy-debug`. |
| "I wrote a mock that returns the expected value, so the test passes!" | A test that cannot fail when the real behavior breaks is a placebo. Probe every new test/isolation guard by breaking the property under test. |
| "I'll test the UI helpers first and add auth/money tests later." | `testing-standards.md` prioritizes money, auth, permissions, and invariants first — never deferred. |

## Red Flags

- Editing application source files or relaxing `testing-standards.md` to make tests pass.
- Writing snapshot/mock-heavy tests that assert implementation details instead of observable spec contracts.
- Letting local `.env.local` leak into test runs instead of explicit test env values.

## Verification

- [ ] Scope resolved mechanically (Window 1/2 via git or Window 3 disk fallback named plainly in report).
- [ ] Priority surfaces from `testing-standards.md` (money, auth, permissions, invariants) covered first.
- [ ] Every new test verified to fail without the behavior (or against a broken invariant) and pass with it.
- [ ] Application code left untouched; any failing product behavior reported for `/selcy-debug` or `/selcy-debt`.

## Portability

Any Agent Skills client on macOS, Linux, Windows. `git` is the only required CLI, identical everywhere — **where the project has it**. A project with no repository gets Window 3, the filesystem scope (Step 2), which is a real mode with a named weakness, not an error and not a silently widened net. Other shell snippets are POSIX reference, not literal scripts: use your agent's cross platform file tools and apply branching logic yourself. No interactive picker → ask any multiple choice question as plain text with the same options.
