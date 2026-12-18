# Phase A: Bootstrap the Board

Run Phase A **once per project**, in your chat, after the `context/` bundle is approved. It creates the kanban cards, records project-level orchestration settings, starts the LAN preview server, and exits so the 60-second gateway dispatcher takes over.

## A0. Confirm the Gate State

1. **No `context/` bundle yet:**
   - If the engineer has not chosen a bootstrap tier, ask once in plain text as a neutral panel — **full (`/selcy-sdd`) or lite (`/selcy-sdd lite`)?** Offer no pre-marked recommendation and do not infer `lite` from apparent project size; only the engineer decides how deep the interview should be.
   - **Single gated `@selcy-sdd` exception:** when `context/` is absent or empty at Phase A0 on a **greenfield** repo, run `@selcy-sdd` (or `@selcy-sdd lite` if chosen) **once** in `<project-dir>`. Act strictly as a verbatim **relay, never the answerer**: forward every interview panel to the engineer word for word, wait for their answers, feed them back, and let `@selcy-sdd` write `AGENTS.md` and `context/`. The moment `context/progress-tracker.md` exists with a Current Goal, this gate closes permanently for the project. Never run `@selcy-audit` or `@selcy-sdd change` automatically — name them if needed.
   - **Brownfield entry rule (when naming a brownfield bootstrap to the engineer):**
     - **Scoped change on an existing tested codebase (`<= 5` change requests, clear blast radius):** name **`/selcy-sdd change`** directly (blast-radius mode: `progress-tracker.md` + atomic `context/feature-specs/<NN>-change-*.md`). Do **not** run full `/selcy-audit` first — pre-auditing an already-tested codebase for a few localized changes burns heavy bootstrap tokens with no safety gain over blast-radius specs.
     - **Unfamiliar or multi-milestone brownfield repo (`> 5` features, missing tests, or no standing standards yet):** name **`/selcy-audit`** first so enduring standards files (`code-standards.md`, `testing-standards.md`, `security-standards.md`) amortize across the roadmap.
2. **Run mechanical bootstrap verification:**

   ```bash
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode bootstrap
   ```

   Stop on exit non-zero (unless `--no-git` applies after explicit engineer acknowledgement of degraded no-git mode).
3. **Inspect `context/progress-tracker.md`:**
   - **Current Phase** says build complete → stop and report.
   - **Current Goal** missing or names no file in `context/feature-specs/` → stop and report the bundle gap.
   - **Completed** → skip; never create cards for completed features.
   - **In Progress** → create/keep its card so Phase B resumes rather than starting over.
   - Change specs from `@selcy-sdd change` are scheduled identically to feature specs.

## A1. Create One Card per Remaining Feature

For each uncompleted feature spec `context/feature-specs/<NN-name>.md`:

```text
kanban_create(
    title="Build <NN>: <feature name>",
    assignee="selcy-orchestrator",
    body="Build the feature in context/feature-specs/<NN-name>.md. "
         "Update context/progress-tracker.md as needed, then implement "
         "exactly as specified. The spec's ## Check When Done is the contract.",
    parents=[<card id of each feature listed in ## Depends-On>],  # omit for Depends-On: none
)
```

### Card Creation Rules

- **Idempotency first:** call `kanban_list(status="todo")` (and `ready`/`blocked`) before creating cards; skip any feature that already has a card.
- **One feature per card, zero-padded two-digit `NN` join key:** `Build 04: ...`, never `Build 4: ...`. Card titles, `opencode run --title`, `feat-<NN>` git tags, review/test sessions, and `session-cost.py` all join on two-digit `NN`. After creation, run `kanban_list` to verify zero-padded numbering matches `context/feature-specs/` filenames.
- **Parents equal DAG edges only:** wire `parents` strictly from the spec's `## Depends-On` plus any overlap edge recorded by `@selcy-sdd` (see [scheduling-and-waves.md](scheduling-and-waves.md)). Never chain cards sequentially when `Depends-On: none` allows parallelism; the dispatcher promotes a card to `ready` only when **all** of its parents reach `done`.
- **Pointer body only:** never paraphrase or summarize the spec in the card body.
- **Design precedes builder:** any card whose spec carries `## Design Reference` runs `@selcy-design` before `@selcy-implement` unless `design/NN-*.md` and the tracker's `## Design` line already exist (see [design-and-scouts.md](design-and-scouts.md#design-runner-and-handoff-gates)).

### One-Time Project Prompts (Record Durably in `context/progress-tracker.md` + First Card)

1. **Session & skill prefixes:** derive the project session prefix once from the project directory basename (e.g. `inventory`, `weather-dashboard`) and detect or ask the build harness skill prefix (`@` vs `/`). Write both to `context/progress-tracker.md` and the first card's comment/metadata.
2. **Concurrency limit (ask once; default `2` if unanswered):**
   > Parallel mode — how many feature builds may run concurrently per wave? (default: 2)
   > a. `1` — serial, one build at a time (safest, slowest wall-clock)
   > b. `2` — `(recommended)` two concurrent builds in isolated git worktrees
   > c. `3` — three concurrent builds (watch provider rate limits above this)
   > d. All ready features in the wave (uncapped — project accepts rate-limit risk)
3. **Role models (`## Models` in `context/progress-tracker.md`):** ask the engineer once which models to use for **`build:`**, **`review:`** (must differ from `build:`), and **`test:`** (plus optional `build fallback:`). Leave any unanswered slot blank rather than guessing a harness default; Phase B blocks until the required role model is named.

### Start the LAN Preview Server & Report Dev Seed Credentials

1. **Pick a fixed free port > 3000:** inspect listening ports (`ss -tlnp` or cross-platform equivalent), pick the lowest free port above `3000`, and record it permanently for this project in `context/progress-tracker.md` and the first card (never move ports silently across ticks).
2. **Launch the project's dev server in the background** on `0.0.0.0:<port>` (from the merged `main` tree, logging to `<project-dir>/dev-server.log`), resolve the host's LAN IP, and probe `http://<lan-ip>:<port>` with `curl`. If it fails to answer, report the startup error and tail of `dev-server.log` rather than claiming it is running.
3. **Attach dev seed credentials to every report:**
   - Read dev login credentials from `SEED_USER_EMAIL` / `SEED_USER_PASSWORD`, the project's seed script, or the auth spec. If the database holds only random mock rows with no usable login, seed one known dev account. Never expose production secrets.
   - If no auth surface has been built yet, state explicitly: *"Auth surface not built yet — no login required until feature NN."*

## A2. Report, Disclose Inert Graph Controls, and Exit

Reply with the ordered card IDs, recorded models and concurrency limit, preview URL + dev credentials, and **explicitly name any orchestration controls that this project's DAG leaves inert**:

- **Pure serial chain (`00 -> 01 -> 02 -> ...` or serialized by module overlap):** state plainly that concurrency `N > 1`, `../wt-<NN>` git worktrees, and wave-batched review titles (`feat-w<N>-review`) will **never fire** because every wave has only one ready feature.

Then stop. Do **not** work any card in Phase A; the gateway dispatcher claims the first ready card on its next 60-second tick.
