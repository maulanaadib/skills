# Scheduling: Dependency Graph, Waves, and Parallel Execution

The feature list is a **DAG**, not a FIFO queue. Independent features build concurrently in isolated git worktrees using a wave-based fan-out / fan-in scheduler.

## Execution Modes (Same Delegation Contract)

- **Universal JSON mode (default on all AI agents — Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code):** `../scripts/orch-state.py` persists wave/feature status and session IDs in `context/.orchestrator-state.json`. The active host agent spawns up to `N` concurrent isolated workers per wave (via native subagents, Orca workers, or `../scripts/runner.py`), waits for drain, merges at fan-in, emits the Progressive Validation Packet, and advances. See [delegation-backends.md](delegation-backends.md).
- **Hermes Kanban mode (optional autopilot adapter):** when running inside Hermes with `kanban` enabled, cards carry `parents` from `## Depends-On` and the 60-second gateway dispatcher promotes ready cards automatically. See [hermes-kanban-backend.md](hermes-kanban-backend.md).

**Invariant across all modes:** every build, review, and test stage runs in an isolated worker invoking `@selcy-implement <NN>`, `@selcy-check review <NN>`, or `@selcy-test <NN>` (or `/` / `$` prefix). Never replace a skill delegation with a hand-written spec summary — doing so strips `@selcy-implement`'s mechanical input-coverage gate, and running review inside the builder's own context shares the builder's blind spots.

## DAG Edges, Atomic Issues, and Mechanical Overlap Serialization

An edge `A -> B` (`B` declares `## Depends-On: A`) means **`B` cannot start until `A` is verified and merged into the integration branch**. Features or atomic issue specs (`04a-summary-csv.md`, `04b-overdue-reminders.md`, `04c-web-ui.md`) declaring `Depends-On: none` enter Wave 1. Never invent edges from list order alone.

**Compute waves mechanically with [wave-plan.py](../scripts/wave-plan.py) (0 tokens, overlap-safe):**
```bash
python3 <skill-dir>/scripts/wave-plan.py "<project-dir>" --pending-only --concurrency 2 --milestone m1-slug
```

`wave-plan.py` reads `## Depends-On`, `## Touches`, and `## Context Needed` across `context/feature-specs/*.md`, detects dependency cycles, **automatically serializes any two specs whose `## Touches` files or directory prefixes collide** (preventing merge conflicts before spawning workers), and outputs exact per-worker context pointers.

**Context-pointer dispatch (never duplicate the whole bundle):**
When fanning out a parallel wave across isolated worktree workers or host subagents (`../wt-<NN>`), pass each worker **only a pointer** — its worktree path, branch `feat/<NN>-<slug>`, and `@selcy-implement <NN>`. Inside the worktree, Tier-1/Tier-2 `AGENTS.md` routing loads only `AGENTS.md`, `progress-tracker.md`, the single issue spec, and the standards listed under `## Context Needed` — keeping each parallel worker compact and immune to late-session compaction spirals.

## Waves and Concurrency Limit

A **wave** is the topological frontier of features whose dependencies are all satisfied simultaneously:
- **Wave 1:** all features with `Depends-On: none` (and disjoint surfaces).
- **Wave `k`:** all features whose dependencies finished and merged in Waves `1..k-1`.

**Concurrency limit:** default **`2`** builds in flight simultaneously (asked once at Phase A1 and recorded in `context/progress-tracker.md`).
- Why `2`: across empirical runs, build sessions consumed ~83% of tokens while review + test consumed ~17%; concurrency `2` halves critical-path wall time on parallelizable DAGs while staying safely below typical provider rate limits.
- If a parallel card hits a provider rate limit, block only *that* card (`B4`) while sibling cards continue; do not silently lower the recorded project concurrency limit.

## Fan-Out (Git Worktrees) and Fan-In (Merge Gate)

### Fan-Out: One Git Worktree per Parallel Feature

Parallel builders must never share a working tree. Determine the **target integration branch** from the bundle: `milestone/<slug>` when using milestone branches (recommended default — see [milestone-workflow.md](milestone-workflow.md)), or `main` when the project explicitly chose trunk-based commits. Before spawning a builder in a multi-feature wave, create an isolated worktree branched from that target branch:

```bash
# Milestone mode (recommended):
python3 <skill-dir>/scripts/milestone-git.py feature-worktree \
  --project-dir "<project-dir>" --milestone "<slug>" --feature "<NN>" --slug "<feat-slug>"

# Trunk-based mode (`main`):
git -C "<project-dir>" worktree add "../wt-<NN>" -b "feat/<NN>" main

# Delegate inside the worktree via runner.py (works for opencode, claude, agy, codex, gemini):
python3 <skill-dir>/scripts/runner.py <runner> spawn --project-dir "<project-dir>/../wt-<NN>" \
  --skill selcy-implement --args "<NN>" --title "<prefix>-<NN>-<slug>" --model <build-model>
```

(On a single-feature serial wave in trunk-based mode, building directly on `main` or on a worktree branch are both valid; keep the preview server pointed at the integration branch.)

### Milestone-Level & Wave-Batched Independent Review

In **milestone mode** (recommended default), defer LLM reviews during per-feature merges (`milestone-git.py merge-feature --defer-review`) so each feature lands via 0-token mechanical gates (`verify-gate.py --review-scope defer` + feature tests), then run **one** consolidated `@selcy-test` pass + **one** consolidated `@selcy-check review milestone <slug>` (`<prefix>-milestone-<slug>-review`) on `<review-model>` across the entire integrated milestone diff before `milestone-git.py finish`. This cuts review token overhead roughly 4× while keeping full 4-lens + standing DoD enforcement before any code reaches `main`.

In **trunk mode**, when a wave ran **two or more sibling builds**, wait until all builds and per-feature `@selcy-test <NN>` sessions in the wave finish, then run **one** shared review session across the wave's independent siblings on `<review-model>`:

```bash
cd "<project-dir>" && opencode run --title "<prefix>-w<N>-review" --model <review-model> --auto \
  "@selcy-check review 01" "@selcy-check review 02"
```

Each invocation still writes its own `context/.reviews/<NN>.md`. Record the `<prefix>-w<N>-review` session ID in **every** card belonging to that wave. Trunk waves with only one feature use the standard per-feature `<prefix>-<NN>-<slug>-review` title.

### Fan-In: Sequential Merge and Drift Check

1. Merge each verified feature branch into the target integration branch (`milestone/<slug>` or `main`) one at a time. In milestone mode use `milestone-git.py merge-feature --defer-review`, which runs `verify-gate.py --mode post-build --review-scope defer` before merging and aborts cleanly on conflict:
   ```bash
   # Milestone mode (0-token mechanical gate per feature; full DoD review enforced at finish):
   python3 <skill-dir>/scripts/milestone-git.py merge-feature \
     --project-dir "<project-dir>" --milestone "<slug>" \
     --feature "<NN>" --branch "feat/<NN>-<feat-slug>" --worktree "../wt-<NN>" --defer-review

   # Trunk-based mode (`main`):
   git -C "<project-dir>" merge --no-ff "feat/<NN>"
   git -C "<project-dir>" worktree remove "../wt-<NN>"
   ```
2. **Any merge conflict is an immediate `B4` block** naming both colliding features — never auto-resolve merge conflicts silently.
3. If one feature in a wave blocked while its siblings passed, merge the passing siblings and advance any downstream wave items that do not depend on the blocked feature; dependents of the blocked feature remain blocked.
4. After each wave merges, delegate `@selcy-sync` via `runner.py` to reconcile `context/progress-tracker.md` and check standards-to-spec drift before starting the next wave. If `@selcy-sync` flags stale specs, report them to the engineer and name `@selcy-sdd specs <feature>`.
5. In milestone mode, once all features in the milestone are merged and verified, run `milestone-git.py finish` to produce the milestone PR into `main` (or local milestone tag) and **stop for human review** — never auto-merge a milestone branch into `main`.
