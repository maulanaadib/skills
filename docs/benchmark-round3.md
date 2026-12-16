# Round 3 benchmark protocol: does Selcy produce better software than the same agent without it?

Rounds 1 and 2 asked whether the gates fire. Round 3 asks whether the **result** is better, at what cost. It is pre-registered here so the metrics cannot be chosen after the results are known.

## Question

For the same product brief, the same builder model, and the same budget: does a run with Selcy produce an app that matches the brief more closely, with fewer defects reaching a human, than a run without it?

## Design

| | Arm A: Selcy | Arm B: Baseline |
|---|---|---|
| Brief | Identical text | Identical text |
| Builder / review / test models | Same models and versions | Same builder; no separate reviewer or tester |
| Entry | `/selcy-sdd`, then `/selcy-orchestrator` unattended | A single prompt containing the brief, then "keep going until it is done" (agent's own planning allowed) |
| Human input | Only owed-decision answers, each logged | Only replies to direct questions, each logged |
| Runner | Same CLI for both arms | Same CLI for both arms |
| Repetitions | **3 per arm** (single runs are anecdotes) | **3 per arm** |

**The brief** must be a realistic small product, not a CLI: email+password auth with roles, a relational DB with a migration, 4–6 CRUD/list features with validation, one background or scheduled job, and a UI. One page of plain-language requirements, written once, frozen before any run. Include 8–10 **hidden acceptance probes** that the brief implies but does not spell out (an authorization boundary, an invalid-input path, a duplicate submit, an empty state, a migration on existing data). The arms never see the probes.

**Separation of roles.** The person who scores must not be the agent that built the app, and should not know which arm produced it (strip `context/`, `design/`, `.reviews/` and commit-message conventions before scoring, or have a third party run the probes).

## Metrics

Fixed before running. "Mechanical" means computed by a script, no judgement.

| # | Metric | How | Kind |
|---|---|---|---|
| M1 | **Spec fidelity** | % of brief requirements met, judged by walking each in the running app | blind, human |
| M2 | **Hidden-probe pass rate** | passed ÷ 8–10 probes | blind, human or scripted |
| M3 | **Defects found by independent audit** | fresh reviewer, same checklist for both arms, counts by severity | blind |
| M4 | **Human interventions** | count and category (decision, bug report, unblock) | log |
| M5 | **Wall-clock to green** | first prompt → full test suite and typecheck pass | log |
| M6 | **Tokens / cost** | from runner output and provider usage; include reviewer and tester sessions | log |
| M7 | **Tests that can fail** | sample 10 tests; mutate the code under test; count tests that go red | mechanical-ish |
| M8 | **Gate quality (Selcy arm)** | gate passes, findings by severity, DoD answered ratio, gates a human had to override | `tools/benchmark_collect.py` |
| M9 | **Rework** | `fix`/`revert` commits after the feature's first completion | `tools/benchmark_collect.py` |

M1–M3 decide the question. M4–M6 are the price. M7–M9 explain *why*.

## Decision rule (written before the runs)

- **Selcy wins** when its median M1 and M2 beat baseline by a margin larger than the spread between repetitions inside either arm, and M6 is within 2× baseline, or the extra cost is smaller than the defect reduction in M3 would justify.
- **No result** when the spreads overlap. Report it as such. Do not run more repetitions until it flips.
- **Selcy loses** when baseline matches M1/M2 at lower M4+M6. Then the finding is which gate cost the most and caught the least (use M8), and that gate is the first deletion candidate.

## Procedure

1. Freeze the brief, probes, models, runner, and budget. Commit them in this file's appendix or a sibling `benchmark/` directory before any run.
2. Run each arm in a clean directory, in randomized order. Start a timer and a log for M4–M6.
3. After each run: `python3 tools/benchmark_collect.py <project-dir> --arm selcy|baseline > results/<arm>-<n>.json`.
4. Strip arm-identifying files, then score M1–M3 (and M7 on a sample) blind.
5. Fill the scorecard below, apply the decision rule, and publish all runs, including failures and aborted ones.

## Scorecard (fill in per run)

| Run | Arm | M1 fidelity | M2 probes | M3 defects (B/S/N) | M4 interventions | M5 time | M6 cost | M9 rework |
|---|---|---|---|---|---|---|---|---|
| 1 | A | | | | | | | |
| 2 | A | | | | | | | |
| 3 | A | | | | | | | |
| 1 | B | | | | | | | |
| 2 | B | | | | | | | |
| 3 | B | | | | | | | |

## Threats to validity (state them in the report)

- One brief proves little about other domains; say so, and repeat with a second brief when possible.
- The Selcy author designed the brief. Have someone else write the hidden probes.
- Model non-determinism is why there are three runs, which still gives wide uncertainty.
- Baseline quality depends on how good the single prompt is. Use a fair, competent prompt, not a strawman.
- Cost accounting differs by runner; record what each runner cannot report (see `runners.md`).
