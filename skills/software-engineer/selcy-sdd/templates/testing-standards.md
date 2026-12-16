# Testing Standards

What must be tested, where, and from which slice onward. A feature spec references this instead of redefining test strategy per feature.

## Strategy

<STRATEGY_PARAGRAPHS>

## Test Pyramid

| Level | What it covers | Runner | Required from |
| --- | --- | --- | --- |
<TEST_PYRAMID_TABLE_ROWS>

## What Must Be Tested First

<FIRST_TESTED_BULLETS>

Money, auth, permissions, and any invariant in `architecture-context.md`. These ship with tests in the same feature, never deferred.

## Naming and Location

<NAMING_BULLETS>

## Definition of Done

The standing bar every feature clears **in addition to** its own `## Check When Done`. Tailor it once at planning time (delete or add lines); do not renegotiate it per feature. `/selcy-check` answers every item for every feature in `context/.reviews/<NN>-*.md`, and `verify-gate.py` fails a completed feature that leaves an item unanswered.

- [ ] Every `Check When Done` item is proven by observed behavior, not read and judged
- [ ] New behavior is covered by tests that fail without the change and pass with it
- [ ] The full test suite, typecheck, and lint pass
- [ ] Error paths and empty/loading states in the spec are handled
- [ ] No secrets, debug output, or dead code are committed
- [ ] Input crossing a trust boundary is validated; auth is checked before reads and mutations
- [ ] Schema or config changes ship with a migration and a stated rollback
- [ ] New critical paths log enough to diagnose a failure (see `error-handling.md`)
- [ ] Any user-facing or public-interface change is documented

<DEFINITION_OF_DONE_BULLETS>

Project-specific items go above as additional `- [ ]` lines. An item that cannot apply is answered `[n/a: <reason>]` in the review, never silently dropped.

A feature is not done because it works. It is done because it is verified against its spec.
