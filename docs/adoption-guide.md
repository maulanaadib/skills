# Progressive Adoption Guide

You do not need all 14 skills on day one. Adopting a full autonomous pipeline before a team trusts the individual gates creates friction and bypass habits. Adopt SELCy in three stages — stop at the stage that matches your project's size and risk.

## Stage 1: Safe Daily Habits (Day 1 — Zero Process Setup)

Install the skills (`node scripts/link-skills.mjs --force`) and use **three standalone skills** on any existing repo without creating a `context/` folder:

- **`/selcy-debug`** whenever something breaks — enforces a tight pass/fail feedback loop, one confirmed hypothesis at a time, `<REDACTED>` secret hygiene, and a regression test.
- **`/selcy-check security`** before a release or client handoff — runs `security-scan.py` (secret scan, tracked `.env` check, dependency audit) and fills the 1-page STRIDE table for auth/PII/payment work.
- **`/selcy-grill`** whenever a technical decision has 2–4 non-obvious paths — settles it in batched panels and records the decision in `decisions/INDEX.md`.

**Success signal:** fewer "patch the symptom" regressions and zero accidentally committed secrets.

## Stage 2: Spec-Driven Feature Loop (Solo Freelancer / Small Feature Work)

Once a project grows past ~3 features or spans multiple chats, introduce the `context/` contract:

- **New small app / MVP:** run `/selcy-sdd lite` once, then build feature by feature in fresh chats with `/selcy-implement <NN>` → `/selcy-check review` → `/selcy-test`.
- **Existing brownfield app:** run `/selcy-audit` once to reverse-engineer `context/` from real code, then use `/selcy-sdd change` before any multi-file refactor.
- **UI-heavy product:** pick *design-first* during `/selcy-sdd` and run `/selcy-design <NN>` before `/selcy-implement <NN>` (uses Open Design MCP, **`impeccable-prototype`** via [Impeccable](https://github.com/pbakaus/impeccable) when no MCP is available, or zero-dependency `static-html-fallback`).

**Success signal:** fresh chats stop reinventing error shapes, auth rules, or library APIs mid-build.

## Stage 3: Autonomous Orchestration, Milestone PRs, and Team CI (Teams of 2–8 & Client Products)

When building multi-milestone products or running unattended feature builds:

1. **Scaffold CI gates early:** run `/selcy-deploy ci --codeowners "@<owner>"` so `.github/workflows/ci.yml` runs tests, `verify-gate.py --mode bootstrap`, and `security-scan.py --fail-on high` on every PR and `milestone/*` push.
2. **Use milestone integration branches (`scripts/milestone-git.py`):** let `/selcy-orchestrator` run waves of features on `feat/<NN>-<slug>` worktrees, gate-merge them into `milestone/<slug>`, and stop at **one human-reviewed PR per milestone** into `main`.
3. **Pick your runner (`scripts/runner.py`):** set `runner:` in `context/progress-tracker.md` (`opencode`, `claude`, `agy`, `codex`, or `gemini`) and verify the delegation probe once before starting.
4. **Enable Team Mode for 2+ engineers:** claim rows with `@owner` + branch, or use per-feature `context/status/<NN>-<slug>.md` drop-ins rolled up by `/selcy-sync` (see `selcy-sync/references/team-mode.md`).
5. **Measure before expanding:** use [benchmark-round3.md](benchmark-round3.md) and `tools/benchmark_collect.py` to track spec fidelity, defects caught, and token cost against your baseline.
