# Scheduling: Dependency Graph, Waves, and Parallel Execution

The feature list is a **DAG**, not a FIFO queue. Independent features build concurrently in isolated git worktrees using a wave-based fan-out / fan-in scheduler.

## Execution Modes (Same Delegation Contract)

- **Kanban mode (autopilot):** cards carry `parents` from `## Depends-On`; the gateway dispatcher promotes cards when all parents complete, and the orchestrator releases up to the concurrency limit into `ready` per wave.
- **Hybrid mode (single chat, no kanban toolset):** Phase A maintains the wave list in chat and `context/progress-tracker.md`, and Phase B spawns up to `N` concurrent `opencode run` delegations per wave, waits for drain, merges at fan-in, and advances.

**Invariant across both modes:** every build, review, and test stage is still an external `opencode run` invoking `@selcy-implement <NN>`, `@selcy-check review <NN>`, or `@selcy-test <NN>` (or `/` prefix). Never replace a skill delegation with a hand-written spec summary in hybrid mode — doing so strips `@selcy-implement`'s mechanical input-coverage gate, and running review inside the orchestrator's own chat shares the orchestrator's blind spots.

## DAG Edges and Overlap Serialization

An edge `A -> B` (`B` declares `## Depends-On: A`) means **`B` cannot start until `A` is verified and merged into `main`**. Features declaring `Depends-On: none` enter Wave 1. Never invent edges from list order alone.

**Module/file overlap forces serialization even without `Depends-On`:**
Two features whose specs name the same module, database migration directory, lockfile, route file, or shared config under `## Named services and surfaces` must **never** run in parallel. `@selcy-sdd` adds overlap edges at freeze time; if an unlinked overlap slips through, detect it before wave fan-out (using a read-only scout if needed), serialize the two features, and record why on the card.

## Waves and Concurrency Limit

A **wave** is the topological frontier of features whose dependencies are all satisfied simultaneously:
- **Wave 1:** all features with `Depends-On: none` (and disjoint surfaces).
- **Wave `k`:** all features whose dependencies finished and merged in Waves `1..k-1`.

**Concurrency limit:** default **`2`** builds in flight simultaneously (asked once at Phase A1 and recorded in `context/progress-tracker.md`).
- Why `2`: across empirical runs, build sessions consumed ~83% of tokens while review + test consumed ~17%; concurrency `2` halves critical-path wall time on parallelizable DAGs while staying safely below typical provider rate limits.
- If a parallel card hits a provider rate limit, block only *that* card (`B4`) while sibling cards continue; do not silently lower the recorded project concurrency limit.

## Fan-Out (Git Worktrees) and Fan-In (Merge Gate)

### Fan-Out: One Git Worktree per Parallel Feature

Parallel builders must never share a working tree. Before spawning a builder in a multi-feature wave, create an isolated worktree branched from `main`:

```bash
git -C "<project-dir>" worktree add "../wt-<NN>" -b "feat/<NN>" main
cd "<project-dir>/../wt-<NN>" && opencode run --title "<prefix>-<NN>-<slug>" --model <build-model> --auto "@selcy-implement <NN>"
```

(On a single-feature serial wave, building directly on `main` or on a worktree branch are both valid; keep the preview server pointed at `main`.)

### Wave-Batched Independent Review

When a wave ran **two or more sibling builds**, wait until all builds and per-feature `@selcy-test <NN>` sessions in the wave finish, then run **one** shared review session across the wave's independent siblings on `<review-model>`:

```bash
cd "<project-dir>" && opencode run --title "<prefix>-w<N>-review" --model <review-model> --auto \
  "@selcy-check review 01" "@selcy-check review 02"
```

Each invocation still writes its own `context/.reviews/<NN>.md`. Record the `<prefix>-w<N>-review` session ID in **every** card belonging to that wave. Waves with only one feature use the standard per-feature `<prefix>-<NN>-<slug>-review` title.

### Fan-In: Sequential Merge and Drift Check

1. Merge each verified feature branch into `main` one at a time:
   ```bash
   git -C "<project-dir>" merge --no-ff "feat/<NN>"
   git -C "<project-dir>" worktree remove "../wt-<NN>"
   ```
2. **Any merge conflict is an immediate `B4` block** naming both colliding features — never auto-resolve merge conflicts silently.
3. If one feature in a wave blocked while its siblings passed, merge the passing siblings and advance any downstream wave items that do not depend on the blocked feature; dependents of the blocked feature remain blocked.
4. After each wave merges into `main`, delegate `@selcy-sync` in an `opencode run` session to reconcile `context/progress-tracker.md` and check standards-to-spec drift before starting the next wave. If `@selcy-sync` flags stale specs, report them to the engineer and name `@selcy-sdd specs <feature>`.
