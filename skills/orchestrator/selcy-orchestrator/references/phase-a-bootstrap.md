# Phase A: Bootstrap Orchestration

Run Phase A **once per project**, interactively, after the `context/` bundle is approved. It initializes `context/.orchestrator-state.json` (plus optional Hermes Kanban cards when running under Hermes autopilot), records project-level orchestration settings (including `design cadence: upfront-all | per-feature`), starts and probes the LAN preview server, and hands off cleanly to Stage 2 (Design) / Phase B (Waves).

## A0. Confirm Host, Detection, and Gate State

1. **Run automatic host & pipeline detection first:**
   ```bash
   python3 <skill-dir>/scripts/orch-state.py detect "<project-dir>"
   ```
   Report the detected host (`universal`, `orca`, `t3code`, or `hermes`), state backend (`universal-json` vs optional `hermes-kanban`), installed CLI runners (`opencode`, `claude`, `agy`, `codex`, `gemini`), design backend signals (`design.open_design_detected`, `design.impeccable_installed`, `design.available_options`), and `pipeline.stage` concisely to the engineer.
2. **No `context/` bundle yet:**
   - If `docs/prd.md` is also absent and the idea is still vague, offer **Stage 0 (`/selcy-brainstorm`)** first so the engineer settles problem, audience, and MVP non-goals before SDD.
   - If the engineer has not chosen a bootstrap tier, ask once in plain text as a neutral panel — **full (`/selcy-sdd`) or lite (`/selcy-sdd lite`)?** Offer no pre-marked recommendation and do not infer `lite` from apparent project size; only the engineer decides how deep the interview should be.
   - **Direct interactive bootstrap:** on a greenfield repo run `/selcy-sdd` (or `/selcy-sdd lite`) interactively with the engineer as a strict verbatim relay/interviewer — never answer interview decisions on the engineer's behalf.
   - **Brownfield entry rule (when naming a brownfield bootstrap to the engineer):**
     - **Scoped change on an existing tested codebase (`<= 5` change requests, clear blast radius):** run **`/selcy-sdd change`** directly (blast-radius mode: `progress-tracker.md` + atomic `context/feature-specs/<NN>-change-*.md`). Do **not** run full `/selcy-audit` first — pre-auditing an already-tested codebase for a few localized changes burns heavy bootstrap tokens with no safety gain over blast-radius specs.
     - **Unfamiliar or multi-milestone brownfield repo (`> 5` features, missing tests, or no standing standards yet):** run **`/selcy-audit`** first so enduring standards files (`code-standards.md`, `testing-standards.md`, `security-standards.md`) amortize across the roadmap.
3. **Ensure seed commit baseline and run mechanical bootstrap verification:**
   Before `00-project-setup` or any worker runs (unless degraded `--no-git` was explicitly acknowledged), ensure `AGENTS.md`, `context/`, and `docs/prd.md` (if present) are committed to git (`chore: seed SELCy context bundle`) so framework scaffolding can never permanently wipe contracts. Then run:

   ```bash
   python3 <skill-dir>/scripts/verify-gate.py "<project-dir>" --mode bootstrap
   ```

   Stop on exit non-zero (unless `--no-git` applies after explicit engineer acknowledgement of degraded no-git mode).
4. **Inspect `context/progress-tracker.md`:**
   - **Current Phase** says build complete → stop and report.
   - **Current Goal** missing or names no file in `context/feature-specs/` → stop and report the bundle gap.
   - **Completed** → skip; never schedule completed features.
   - **In Progress** → keep active so Phase B resumes rather than starting over.
   - Change specs from `@selcy-sdd change` are scheduled identically to feature specs.

## A1. Initialize Universal State (and Optional Hermes Kanban Cards)

1. **Compute the overlap-safe DAG, start the milestone branch, and initialize `context/.orchestrator-state.json`:**
   Compute the wave plan and create `milestone/<slug>` **first** while the working tree is clean right after the seed commit (`chore: seed SELCy context bundle`):
   ```bash
   python3 <skill-dir>/scripts/wave-plan.py "<project-dir>" --pending-only --concurrency 2 --milestone <slug>
   python3 <skill-dir>/scripts/milestone-git.py start --project-dir "<project-dir>" --milestone <slug> --base main
   ```
   Then initialize durable orchestration state on `milestone/<slug>` and commit `context/.orchestrator-state.json` so subsequent `merge-feature` calls see a clean working tree (if `orch-state.py init` already ran before `milestone-git.py start`, commit `context/.orchestrator-state.json` before calling `start`):
   ```bash
   python3 <skill-dir>/scripts/orch-state.py init "<project-dir>" \
     --host <detected-host> --delegation <native-subagent|cli-runner|orca-worker|auto> \
     --runner <runner> --design-cadence <upfront-all|per-feature> --milestone <slug> --concurrency <N>
   git add context/.orchestrator-state.json
   git commit -m "chore: initialize SELCy orchestrator state"
   ```
2. **Optional Hermes Kanban adapter:** only if `orch-state.py detect` reported `hermes_kanban_active: true`, also create one card per uncompleted feature spec (`Build <NN>: <feature name>`) following [hermes-kanban-backend.md](hermes-kanban-backend.md). Never reference or call `kanban_*` tools on non-Hermes agents.

### One-Time Project Prompts (Record Durably in `context/progress-tracker.md` + `context/.orchestrator-state.json`)

1. **Session & skill prefixes + delegation adapter:** derive the project session prefix once from the project directory basename (e.g. `inventory`, `weather-dashboard`), confirm the delegation adapter (`native-subagent`, `cli-runner`, or `orca-worker`), and record the build harness skill prefix (`@`, `/`, or `$`) when using a CLI runner.
2. **Design backend & cadence (when any spec carries a non-empty `## Design Reference` and `design backend:` / `design cadence:` are not yet in `context/ui-context.md`):**
   - **Design backend (always offer explicit choices using `orch-state.py detect`'s `design.open_design_detected` & `design.available_options`):**
     - *If `open_design_detected: true` (Condition A):* offer (a) `open-design` / `open-design-windows` (`(recommended for MCP visual exploration)`, with 2-retry / 6-min `503` circuit-breaker), (b) `impeccable-prototype` (fast local HTML+CSS ~3–5 min/screen + 63-rule WCAG AA audit), (c) `static-html-fallback` (zero-dependency local HTML+CSS), or (d) `declined` (build direct without UI prototypes).
     - *If `open_design_detected: false` (Condition B):* offer (a) `impeccable-prototype` (`(recommended when Impeccable is installed or installable)`), (b) `static-html-fallback` (`(recommended on offline or zero-dependency hosts)`), (c) start/install Open Design MCP first and re-detect, or (d) `declined`.
     Record `design backend: <choice>` in `context/ui-context.md`.
   - **Design cadence (default `upfront-all`):**
     > UI prototype cadence — when should `/selcy-design` generate and send mockups for your approval?
     > a. **`upfront-all`** — `(recommended default)` generate ALL UI prototypes upfront (`/selcy-design full`) in one warm session and wait for your single approval before implementing ANY code
     > b. **`per-feature`** — generate and approve each UI feature's prototype right before building that feature (only for exploratory data models expected to reshape mid-build)
     Record `design cadence: <upfront-all|per-feature>` in `context/ui-context.md` and pass `--design-cadence` to `orch-state.py init` (defaults to `upfront-all`). `verify-gate.py --mode pre-build` enforces this choice mechanically.
3. **Concurrency limit (ask once; default `2` if unanswered):**
   > Parallel mode — how many feature builds may run concurrently per wave? (default: 2)
   > a. `1` — serial, one build at a time (safest, slowest wall-clock)
   > b. `2` — `(recommended)` two concurrent builds in isolated git worktrees
   > c. `3` — three concurrent builds (watch provider rate limits above this)
   > d. All ready features in the wave (uncapped — project accepts rate-limit risk)
4. **Role models (`## Models` in `context/progress-tracker.md`):** ask the engineer once which **exact model IDs** to use for **`- build:`**, **`- review:`** (must differ from `build:`), and **`- test:`** (one bullet line per role, matching the `progress-tracker.md` template). Never write prose placeholders (such as `host-assigned model` or `selcy-builder subagent`) — `verify-gate.py --mode pre-build` rejects missing/placeholder `build:` and `review:` entries and verifies `Reviewer-Model:` against `review:`. Leave any unanswered slot blank until the engineer names it.

### Start the LAN Preview Server & Report Dev Seed Credentials

1. **Pick a fixed free port > 3000:** pick the lowest free port above `3000` and record it permanently in `context/progress-tracker.md` and `context/.orchestrator-state.json` (`--preview-url`) — never move ports silently across runs.
2. **Launch and probe:** start the project's dev server on `0.0.0.0:<port>` (logging to `<project-dir>/dev-server.log`), then run `python3 <skill-dir>/scripts/orch-state.py probe-preview --url "http://127.0.0.1:<port>"`. Never report a preview URL until `probe-preview` returns `ok: true`; if it fails, report the startup error and tail of `dev-server.log`.
3. **Attach dev seed credentials to every report:**
   - Read local dev login credentials from `SEED_USER_EMAIL` / `SEED_USER_PASSWORD`, the seed script, or the auth spec, and record them with `--dev-creds` in `orch-state.py`. Never expose production secrets.
   - If no auth surface has been built yet, state explicitly: *"Auth surface not built yet — no login required until feature NN."*

## A2. Report, Disclose Inert Graph Controls, and Hand Off

Reply with the ordered wave plan, recorded models, `design cadence`, delegation backend, probed preview URL + dev credentials, and **explicitly name any orchestration controls that this project's DAG leaves inert**:

- **Pure serial chain (`00 -> 01 -> 02 -> ...` or serialized by module overlap):** state plainly that concurrency `N > 1` and parallel worktree fan-out will **never fire** because every wave has only one ready feature.

- **In Hermes Kanban mode:** exit Phase A without working any card so the 60-second gateway dispatcher claims the first `ready` card.
- **In Universal JSON mode (all other AI agents):** proceed immediately into **Stage 2 (Upfront Design)** if `design cadence: upfront-all` has undesigned/unapproved UI specs, or into **Phase B (Wave 1)** otherwise.
