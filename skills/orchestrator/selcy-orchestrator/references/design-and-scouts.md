# Design Runner Gates, Read-Only Scouts, and Session Hygiene

Supporting protocols loaded on demand during Phase B of `selcy-orchestrator`.

## Design Runner and Handoff Gates

`@selcy-design` is the **only** delegated skill with a runner choice because its output is visual (`design/NN-*.md`, `design/NN-<slug>-ref.html`, `design/NN-<slug>.png`). Ask the engineer once per design-first project which runner to use, record it in `context/progress-tracker.md` and a card comment, and reuse it:

1. **Headless CLI runner via `../scripts/runner.py` (default for unattended / batch UI work):** spawns a titled session (`<prefix>-<NN>-design`) on the configured runner (`opencode`, `claude`, `agy`, `codex`, or `gemini`) that leaves a full audit trail.
2. **Interactive host session (default when the engineer is live in chat with Open Design MCP connected):** calls `mcp__open_design__start_run` / `get_run` directly in the orchestrator host session, runs `@selcy-design`'s `link-design-artifact.py` and `check-design-artifact.py` helpers, and drops PNGs straight into chat. (See `@selcy-design`'s Open Design gotchas note #2 if an external MCP `full_plan` run stops before artifact production.)

`@selcy-implement`, `@selcy-check`, and `@selcy-test` **never** run inside the orchestrator's own session — they always delegate via `../scripts/runner.py`.

### Gate 1: Design Artifact Exists Before Builder Spawns (Serial, Parallel Waves & `upfront-all`)

`../scripts/wave-plan.py` emits `"needs_design": true` for every spec (including atomic splits such as `02a`, `04c`) that carries a non-empty `## Design Reference`. Before spawning any builder — and **before dispatching parallel worktrees** for any wave — run `../scripts/verify-gate.py "<project-dir>" --mode pre-build --feature <NN>` (and `@selcy-design`'s `check-design-artifact.py --feature <NN>` when non-`DECLINED`):
- **`design cadence: upfront-all`:** `verify-gate.py --mode pre-build` mechanically blocks **every** feature (including `00`) until **all** `needs_design: true` specs have passing `design/XX-*.md`, valid non-empty `design/XX-*-ref.html`, `.png` screenshots, `feature XX designed` lines in `progress-tracker.md`, and `design_approved: true` in `context/.orchestrator-state.json`. Run `/selcy-design full` first, deliver all prototypes to the engineer, and wait for explicit approval before starting implementation.
- **`design cadence: per-feature`:** before building UI feature `<NN>`, `design/NN-*.md` + valid `-ref.html` + `.png` + `feature NN designed` + `design_approved: true` must exist and be committed on `milestone/<slug>` before builder worktrees branch off. Never let parallel `@selcy-implement` workers race on `design/` or invent divergent UI without an approved frame.

### Gate 2: Prototype Hand-Back and Mechanical Engineer Approval

When `@selcy-design <NN>` (or `/selcy-design full`) finishes with `check-design-artifact.py` exiting `0`:
1. Update state via `../scripts/orch-state.py update "<project-dir>" --feature <NN> --status awaiting_design_approval --design-approved false`.
2. Send the hand-back reply listing the feature name, every PNG + `-ref.html` path (one per line — or inline visual preview if the host supports it), the backend (`open-design`, `open-design-windows`, `impeccable-prototype`, or `static-html-fallback`), any Open Design `previewUrl`, and: *"Design complete for feature NN; the builder has not run yet. Please review and approve before implementation starts."*
3. **Wait for explicit engineer approval — silence is never approval.** Once the engineer approves (or requests revisions and approves the revision), record approval mechanically:
   ```bash
   python3 <skill-dir>/scripts/orch-state.py approve-design "<project-dir>" --feature <NN|all>
   ```
   Only after `approve-design` succeeds (and `verify-gate.py --mode pre-build` exits `0`) may `@selcy-implement` spawn.

## Read-Only Scouts

Four high-volume reading tasks consume turn budget without requiring write access:

1. **Failed build transcript triage (`B2`/`B4`):** separating a contract-defined *bug* from an *owed decision*.
2. **Session forensics (`B0`/`B1b`):** identifying the canonical `<prefix>-<NN>` build session across `opencode session list`.
3. **Wave-overlap detection:** scanning `## Named services and surfaces` across candidate wave specs for shared modules, routes, lockfiles, or migrations.
4. **Contract-drift inspection:** checking `git diff --stat context/` after a builder exits.

For these four reads, the worker may spawn a **read-only scout subagent on the cheapest model** (falling back to inline reading and noting so when the host has no subagent tool). Enforce four hard boundaries:
- **Strictly read-only:** writes no code, edits no `context/` file, touches no kanban tool.
- **Cheapest model tier:** comprehension only; never spend build-model quota on log scrolling.
- **Findings, never decisions:** reports *"line 412 failed on missing env var named in Stage 5c — bug"*, never *"so deploy to X"*.
- **Persist before turn end:** write scout findings into a card comment and summarize in the chat reply so the next stateless tick retains them.

## Session Hygiene and Cleanup

`opencode session list` is the engineer's audit trail. Keep it searchable with five rules:

1. **Title every `opencode run` without exception:** builds (`<prefix>-<NN>-<slug>`), reviews (`<prefix>-<NN>-<slug>-review` or `<prefix>-w<N>-review`), tests (`<prefix>-<NN>-<slug>-test`), verifies (`<prefix>-<NN>-<slug>-verify`), and probes (`<prefix>-probe-<purpose>`). Never spawn an untitled session; if a flag fails, stop and ask.
2. **One build session per feature:** always check `opencode session list --format json` before `B1a`. If a prior tick created `<prefix>-<NN>...` without recording the ID, adopt it; if duplicates already exist, adopt the most recent and list all duplicates in your report without deleting them.
3. **Conservative cleanup at card close:** keep all build, review, test, and verify sessions permanently as evidence. If provably empty or untitled sessions belong to a **completed** feature, list pre-written `opencode session delete <id>` commands in your report and ask the engineer before deleting. Never delete sessions belonging to an `In Progress` feature.
4. **Never delete sessions you did not create:** leave external smoke/probe sessions (`QWEN_OK`, `MIMO_OK`, manual runs) untouched and name them if the list is noisy.
5. **Flag session-count bloat:** whenever total project sessions exceed completed features abnormally, note the count and session titles on the card so the engineer can audit or prune.
