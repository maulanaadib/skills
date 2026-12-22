# Milestone Integration Branches and PR Workflow

To keep autonomous runs fast **without** sacrificing human review before code lands on `main`, group features into milestones and route every git transition through [milestone-git.py](../scripts/milestone-git.py).

## The Branch Model

| Layer | Branch / Artifact | Owner | Rule |
| --- | --- | --- | --- |
| Release line | `main` | Human engineer | Protected. Orchestrator **never** auto-merges into `main`. |
| Milestone | `milestone/<id>-<slug>` (e.g., `milestone/m1-auth`) | Orchestrator | One integration branch per milestone of features in `progress-tracker.md`. |
| Feature | `feat/<NN>-<slug>` in `../wt-<NN>` | Builder worker | Short-lived branch off the milestone branch. Tagged `feat-<NN>` on completion. |
| Human brake | One PR `milestone/<id>-<slug>` → `main` (or local tag `milestone-<id>`) | Human engineer | Created once all features in the milestone pass review, tests, and `verify-gate.py`. |

Solo trunk-based projects that explicitly chose **trunk-based on `main`** at `/selcy-sdd` Stage 5b continue to commit directly to `main` as before. Milestone mode is the recommended default for teams, client deliverables, and autonomous multi-feature runs.

## Four-Step Lifecycle

### 1. Start the milestone integration branch (Phase A)

```bash
python3 <skill-dir>/scripts/milestone-git.py start \
  --project-dir "<project-dir>" --milestone m1-auth --base main
```

### 2. Spawn each feature in its own worktree off the milestone branch (Phase B fan-out)

```bash
python3 <skill-dir>/scripts/milestone-git.py feature-worktree \
  --project-dir "<project-dir>" --milestone m1-auth --feature 01 --slug login
```

Delegate `@selcy-implement 01` via [runner.py](../scripts/runner.py) inside the returned `worktree` path. If `/selcy-grill` + `/selcy-sync` updates any `context/` file while a worker is paused in `../wt-<NN>`, commit those `context/` changes on `milestone/<slug>` and sync/rebase `milestone/<slug>` into `../wt-<NN>` before resuming the worker so it never reads stale contracts.

### 3. Fast gate-checked fan-in merge into the milestone branch (Phase B3)

After `@selcy-implement 01` finishes and the project test suite is green, merge the feature branch into `milestone/<slug>` with **fast 0-token mechanical gates** (`--defer-review` defers the LLM 4-lens + standing DoD review to Step 3b while still mechanically enforcing tracker `Completed`, clean working tree, `feat-01` tag, expected branch, `docs/CHECK.md`, and zero `context/` forgery):

```bash
python3 <skill-dir>/scripts/milestone-git.py merge-feature \
  --project-dir "<project-dir>" --milestone m1-auth \
  --feature 01 --branch feat/01-login --worktree "../wt-01" --defer-review
```

*(Omit `--defer-review` only if you intentionally want a full distinct-model `@selcy-check review 01` before merging this individual high-risk feature.)*

`merge-feature` runs [verify-gate.py](../scripts/verify-gate.py) (`--mode post-build --expected-branch feat/01-login --review-scope defer`) **before** merging with `--no-ff`. If the gate fails, it refuses to merge. If git hits a merge conflict, it aborts the merge cleanly and returns `"conflict": true` with the colliding file list — the orchestrator immediately blocks via `B4` and never resolves conflicts silently.

### 3b. Milestone quality gate (ONCE across the integrated milestone branch)

Once all features in the milestone are merged onto `milestone/m1-auth`, run the non-builder brakes **once** across the integrated branch (`main..milestone/m1-auth`):

1. **Independent 4-lens + standing DoD review (`<review-model>` != `<build-model>`):** run `@selcy-check review milestone m1-auth` scoped to production code and migrations first (`git diff main..HEAD -- ':!test/**' ':!context/**'`, inspecting test files selectively under the Tests lens), writing `context/.reviews/milestone-m1-auth.md` with `Reviewer-Model: <review-model>`, ranked findings, and every `## Definition of Done` item answered, then commit it. Fix any `blocks close` findings via `@selcy-debug` before finishing — and for security `blocks close` fixes (auth, RBAC, IDOR, secrets, or injection), run a **targeted distinct-model reviewer re-pass** on the fix commit(s) before `finish`.
2. **UI Live Token Parity & Visual Fidelity (for UI features):** run `check-design-artifact.py "<project-dir>" --feature <NN> --verify-live-css <ui-src-dir>` and verify side-by-side Prototype vs Live screenshots (`1360x900` & `390x844`) so implemented CSS/layout matches the approved `-ref.html` contract.
3. **Risk-triggered independent tests (`<test-model>`):** run `@selcy-test` on `milestone/m1-auth` **only** when builder tests miss a `testing-standards.md` critical invariant (auth, money, permissions, migrations/jobs), when the Tests lens flags a coverage gap, or on brownfield `/selcy-sdd change` work — and commit any added test files. Skip redundant cold-context `@selcy-test` sessions when builder tests already pass and cover every critical invariant.
4. **Deterministic security scan & triage:** run `security-scan.py --write-check-md docs/CHECK.md` (and fill the STRIDE table when touching auth/PII/money). If the scan exits `1` (`ok: false`), fix any real secret or tracked `.env` before finishing, or explicitly triage non-production doc examples / test fixtures (e.g. `selcy-ignore-secret` inline marker or disposition note in `docs/CHECK.md` / `context/debt.md`).

### 4. Finish the milestone and stop for human review

Before running `finish`, update any stale `## Current Phase` / `## Current Goal` headers in `context/progress-tracker.md` so they reflect the completed milestone rather than earlier history, and commit.

```bash
# With GitHub remote (`gh` installed): pushes milestone branch and opens PR
python3 <skill-dir>/scripts/milestone-git.py finish \
  --project-dir "<project-dir>" --milestone m1-auth \
  --features 01,02,03 --base main --tag --open-pr

# Local-only repo (no remote): verifies features + milestone DoD, writes summary, tags milestone-m1-auth
python3 <skill-dir>/scripts/milestone-git.py finish \
  --project-dir "<project-dir>" --milestone m1-auth \
  --features 01,02,03 --base main --tag
```

`finish` runs `verify-gate.py --mode post-build --review-scope milestone --milestone m1-auth` for every listed feature — refusing to tag or open a PR if `context/.reviews/milestone-m1-auth.md` is missing or leaves any Definition of Done `- [ ]` item unanswered — and reports `missing_feature_tags` if any listed feature lacks its `feat-<NN>` (or `cp<NN>`) tag. The generated PR body includes every feature's spec goal, `feat-<NN>` tag, review finding counts (`B/S/N`), Definition of Done ratio, open debt rows, diffstat, and a human review checklist. The orchestrator reports the PR URL (or local branch + tag) to the engineer and **stops**; merging to `main` belongs to the human.
