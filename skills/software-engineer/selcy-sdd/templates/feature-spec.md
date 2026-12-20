<FEATURE_TITLE>

## Goal

<ONE_TO_THREE_SENTENCE_GOAL>

## Context Needed

<!-- Exact subset of context/ files required for this spec (Tier 2 on-demand list from AGENTS.md). Builders read ONLY these plus AGENTS.md and progress-tracker.md. -->
<CONTEXT_FILES_LIST>

## Touches

<!-- Disjoint files/directories this spec creates or edits (used by scripts/wave-plan.py to schedule parallel workers without merge conflicts). -->
<TOUCHED_PATHS_LIST>

## Depends-On

<!-- `none` or comma-separated spec IDs (e.g., `00, 01`) that must merge before this spec starts. -->
<DEPENDS_ON_IDS>

## Design

<DESIGN_BULLETS_OR_PARAGRAPHS>

## Implementation

<IMPLEMENTATION_STEPS>

## Dependencies

<DEPENDENCIES>

## Scope Limits

<SCOPE_LIMIT_BULLETS>

## Design Reference

<CONDITIONAL SECTION — print this section ONLY on a design-first project.
When state records build-direct, omit the heading and the block entirely;
do not print the heading with `None.` underneath, because every downstream
reader (`/selcy-design` Step 0, `/selcy-check` review, orchestrator
scheduling) tests for the section's presence and a `None.` body still
passes that test. On a design-first project, for a feature with UI: the
path to the validated prototype — `design/NN-<slug>.md` +
`design/<project>-ref.html` from `/selcy-design`, plus the
one-line note "build to this frame". On a design-first project, for a
feature with no UI: write `None.` A builder that cannot find this section
redesigns the screen from taste; a reviewer that cannot find it has
nothing to compare the render against. When `-ref.html` exists, the builder
must also write its compliance note to `docs/CHECK.md` before commit (do not
add `docs/CHECK.md` to `## Touches` solely for this note, so parallel UI
specs are not artificially serialized).>

## Check When Done

<CHECK_BULLETS>

Every item in this list is a command someone will run from a terminal against the
running feature, not a sentence about the code. Write each item so the engineer running
`/selcy-check verify` can execute it and copy back what it printed. An item with no
command — "the code is clean", "validation is correct" — is not a check; it is an
opinion that cannot fail, and a verify that cannot fail it has done nothing.

## Commit and Push

This feature is only ready to commit after `Check When Done` passes and the test suite is green. Not before, not on the promise of fixing it later.

The order is fixed:

1. Every item in `Check When Done` passes.
2. Tests pass (`<TEST_COMMAND>`).
3. Lint and typecheck pass (`<LINT_COMMAND>`, `<TYPECHECK_COMMAND>`).
4. Commit to the branch the bundle names. This is written, not asked:
   - If the bundle's branch strategy is **milestone integration branches** (recommended default) — commit on the feature's short branch (`feat/<NN>-<slug>`) branched from `milestone/<id>-<slug>`. The orchestrator merges verified features into the milestone branch and stops at one human-reviewed PR into `main`.
   - If the bundle's branch strategy is **feature branches** — create `<BRANCH_NAME>` and commit there. Do not ask which one; the bundle named it.
   - If the bundle's branch strategy is **trunk-based on `main`** — commit to `main`. Do not ask. The engineer already answered this at planning time, and asking again in an unattended build blocks every feature on a question that was settled.
   - Only ask if the bundle names no branch strategy at all. Then ask once, as a decision panel: **milestone integration branch (`milestone/m1-...` + `feat/<NN>` branches, PR per milestone into `main`)** (recommended), **feature branch per PR**, or **trunk-based on `main`**. Never commit silently, and never pick the branch without asking.
5. Commit with a message that names the feature: `<COMMIT_MESSAGE>`.
6. Push to the chosen branch. Never force push.

If any step fails, stop and fix it before committing. A red test or a failed check is a stop condition, not a thing to commit around.

**A deliberate red test is a report, not a repair.** A suite sometimes carries a test that is red on purpose — written failing to record a known bug, a missing behavior, or a decision not yet made. When step 2 meets one, "make the suite green" is the wrong move: the red is the record, and deleting the test or forcing it past the failure destroys it. Stop, name the red test and what it records in `progress-tracker.md` under Open Questions, and route it — `/selcy-debt` for a pre-existing bug, `/selcy-grill` for a decision still owed. The green-suite requirement is not satisfied by removing the report; it is satisfied when the report is handled, or when the engineer accepts it as open. Green tests never close a feature on their own, and one deliberately red test never blocks one alone either — but it must be named and owned before the commit, never silently greened over.

## Progress Tracker

When this feature lands, update `context/progress-tracker.md`. This section is mandatory: without it the next chat starts blind.

- Move `<FEATURE_NAME>` from **Next Up** to **In Progress** at build start, then to **Completed** when `Check When Done` passes.
- Add to **Open Questions**: <OPEN_QUESTIONS_TO_RAISE_OR_RESOLVE>
- Add to **Architecture Decisions**: <DECISIONS_THIS_FEATURE_RECORDS>
- Add one line to **Session Notes**: <ONE_LINE_RESUME_NOTE>
- Do not touch other features' rows. If this fix turns out to cross a feature boundary, stop and say so instead of editing another spec's scope.
