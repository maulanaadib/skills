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

Delegate `@selcy-implement 01` via [runner.py](../scripts/runner.py) inside the returned `worktree` path.

### 3. Gate-checked fan-in merge into the milestone branch (Phase B3)

After independent `@selcy-check review 01` and `@selcy-test 01` pass:

```bash
python3 <skill-dir>/scripts/milestone-git.py merge-feature \
  --project-dir "<project-dir>" --milestone m1-auth \
  --feature 01 --branch feat/01-login --worktree "../wt-01"
```

`merge-feature` runs [verify-gate.py](../scripts/verify-gate.py) (`--mode post-build --expected-branch feat/01-login`) **before** merging with `--no-ff`. If the gate fails, it refuses to merge. If git hits a merge conflict, it aborts the merge cleanly and returns `"conflict": true` with the colliding file list — the orchestrator immediately blocks via `B4` and never resolves conflicts silently.

### 4. Finish the milestone and stop for human review

```bash
# With GitHub remote (`gh` installed): pushes milestone branch and opens PR
python3 <skill-dir>/scripts/milestone-git.py finish \
  --project-dir "<project-dir>" --milestone m1-auth \
  --features 01,02,03 --base main --tag --open-pr

# Local-only repo (no remote): verifies features, writes summary, tags milestone-m1-auth
python3 <skill-dir>/scripts/milestone-git.py finish \
  --project-dir "<project-dir>" --milestone m1-auth \
  --features 01,02,03 --base main --tag
```

The generated PR body includes every feature's spec goal, `feat-<NN>` tag, review finding counts (`B/S/N`), Definition of Done ratio, open debt rows, diffstat, and a human review checklist. The orchestrator reports the PR URL (or local branch + tag) to the engineer and **stops**; merging to `main` belongs to the human.
