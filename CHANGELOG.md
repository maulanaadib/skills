# Changelog

All notable changes to the SELCy Agent Skills catalog are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this catalog follows [Semantic Versioning](https://semver.org/).

## [2.6.2] - 2026-12-27

### Added
- **Structured `design_session_id` tracking (`orch-state.py`, `selcy-orchestrator/SKILL.md`, `agents/selcy.md`):** added `--design-session-id` to `orch-state.py update` and preserved `design_session_id` per feature across `init`/`status`/`update` so orchestrators check active designer sessions structurally rather than storing IDs in free-text `--note` (preventing duplicate concurrent designer spawns and `design/` overwrite races).
- **Disposable resource cleanup rule (`agents/selcy-builder.md`, `selcy-implement/SKILL.md`):** included from `03ae696`, requiring builders to stop/remove per-worktree Docker test containers, temp dev servers, and scratch files before commit/handoff.
- **Regression suite (`tools/test_scripts.py`):** added `TestV262LiveAuditFixes` covering milestone-scoped context-diff warnings and `design_session_id` persistence.

### Fixed
- **False-positive `Committed context/` warnings on milestone feature branches (`verify-gate.py`):** `check_committed_context_modifications()` now resolves `merge-base(milestone/<slug>, HEAD)` first (using `--milestone` or `context/.orchestrator-state.json`) and skips `merge-base(main, HEAD)` when `HEAD` sits directly on a `milestone/*` branch, stopping prior features' contract edits from spamming every subsequent feature's post-build gate.
- **Operational guardrails from live audit (`open-design-backend.md`, `agents/selcy-designer.md`, `selcy-orchestrator/SKILL.md`, `selcy-implement/SKILL.md`, `selcy-debug/SKILL.md`, `agents/selcy.md`):** forbid debugging/patching Open Design daemon source internals or copying `.file-versions/` snapshots manually; mandate refreshing `--dev-creds` after auth lands; document `agentRules: false` in `next.config.*` for Next.js 16+ so `AGENTS.md` is not auto-rewritten across worktrees; and forbid raw `cat` / unmasked dumps on client auth config files (e.g. `~/.claude/settings.json`, `~/.codex/auth.json`).

## [2.6.1] - 2026-12-27

### Added
- **Zero-token codebase symbol map (`selcy-implement/scripts/codebase-map.py`):** Python 3 stdlib script (<0.5s, zero LLM tokens, `--max-chars` budget, `--json` mode) listing exported functions, classes, components, and types per directory (shared `core`/`lib` directories prioritized first, tests/docs/vendor directories excluded) so fresh per-feature builders reuse existing project helpers without burning 15–30 blind search turns or duplicating code.
- **Explicit design-backend detection & Condition A / Condition B choice panels (`orch-state.py detect`, `selcy-sdd`, `selcy-design`, `phase-a-bootstrap.md`):** `orch-state.py detect` now reports `design.open_design_detected`, `design.impeccable_installed`, `design.recommended_backend`, and `design.available_options`; both when Open Design MCP is detected active and when it is absent, SELCy always presents explicit prototyping backend choices (`open-design`/`open-design-windows`, `impeccable-prototype`, `static-html-fallback`, or `declined`) rather than locking into Open Design without offering fast local alternatives.
- **Open Design `503` / gateway circuit-breaker & Git-safe external artifact copy (`open-design-backend.md`, `link-design-artifact.py`, `agents/selcy-designer.md`):** caps Open Design `503`/gateway retries at 2 retries (~6 minutes total wait) instead of multi-hour `sleep` loops, and automatically materializes external Open Design HTML files as portable in-repo copies (`copied_external_git_safe`) inside Git repositories so pushed branches never carry dangling external symlinks.
- **Quality-preserving builder & orchestrator efficiency rules (`selcy-implement/SKILL.md`, `selcy-debug/SKILL.md`, `selcy-orchestrator`, `agents/`):** added contract-subordinate module reuse, caller blast-radius `grep` checks before editing shared code, batched package/type shell checks, deferred `.png` raster reads until Step 4 visual verification, and strict bans on falling back to unscoped generic host subagents (`general`) or spawning separate `selcy-builder` sessions solely to edit two post-merge tracker lines.
- **Regression suite (`tools/test_scripts.py`):** added `TestV261RealCaseImprovements` (5 end-to-end unit tests).

### Changed
- **Upfront-all UI prototyping as recommended default (`orch-state.py init`, `selcy-sdd`, `selcy-design`, `phase-a-bootstrap.md`, `README.md`):** `/selcy-design full` (`design cadence: upfront-all`) is now the default cadence so all UI prototypes are generated in one warm session and approved once before implementation waves run uninterrupted (`per-feature` remains available when requested).

### Fixed
- **Annotated `None. (...)` / `N/A — ...` `## Design Reference` parsing & live `needs_design` reconciliation (`orch-state.py`, `wave-plan.py`, `verify-gate.py`):** no-UI specs carrying explanatory notes such as `None. (No UI surface — pure domain contract.)` or `- N/A — CLI only` are now recognized cleanly as `needs_design: false`, and `orch-state.py status`/`update`/`approve-design` refresh `needs_design` live from disk.
- **`## Models` template & legacy inline-italic parser (`selcy-sdd/templates/progress-tracker.md`, `verify-gate.py`):** updated the SDD tracker template to 3 explicit `- build:` / `- review:` / `- test:` bullets matching `verify-gate.py`, and taught `verify-gate.py` to also parse legacy single-line `_build: ... — review: ... — test: ..._` entries cleanly.

## [2.6.0] - 2026-12-23

### Added
- **Model-neutral portable role templates (`agents/`):** added `agents/selcy.md`, `agents/selcy-builder.md`, `agents/selcy-reviewer.md`, `agents/selcy-designer.md`, `agents/agents.example.json`, and `agents/README.md` with zero hardcoded provider names, model IDs, or machine paths.
- **Cross-client agent installer (`scripts/install-agents.mjs`):** zero-dependency Node ESM script that renders `agents/*.md` into native custom agent files for **OpenCode** (`mode`, `variant`, ordered `*.env`/`*.env.*`/`*.env.example` permissions), **Claude Code** (`effort`, `skills[]`, `disallowedTools: [Edit, Write]`), **Codex** (TOML + `sandbox_mode = "read-only"`), and **Antigravity** (`mainAgent`/`subagent`, `model`, `effort`, `commandExecutionPolicy: sandbox`, read-only `tools`). Includes distinct build/review model validation, generated-marker overwrite protection, `--dry-run`, `--scope user|project`, `--uninstall`, and `--verify` (OpenCode).
- **Anti-drift lint & regression tests (`tools/lint_skills.py`, `tools/test_scripts.py`):** validates `agents/*.md` required frontmatter keys, skill references, and absence of hardcoded `model:` / provider strings; added `TestInstallAgents` covering all four targets, safety guards, and error paths.

## [2.5.0] - 2026-12-22

### Added
- **Spec branch-slug lint (`verify-gate.py`):** `--mode pre-build` now warns when a `feat/<NN>-...` branch named in `## Commit and Push` disagrees with the slug derived from the spec filename (non-blocking, skips `local-only` specs).
- **Unresolved global `stale:` marker warning (`verify-gate.py`, `selcy-grill/SKILL.md`, `selcy-sync/SKILL.md`):** `--mode pre-build` now warns when `Session Notes` carries an unresolved global standards `stale:` line (e.g. `_stale: security-standards.md — ...`) written by `/selcy-grill` that lacks `[synced YYYY-MM-DD]`/`[resolved]`/`[cleared]`, without false-matching another feature's spec marker or relaxing hard `FAIL` on feature-specific `stale:` lines. `/selcy-sync` appends `[synced YYYY-MM-DD]` after checking it to preserve history.
- **Worktree contract-sync rule on resume (`selcy-orchestrator/SKILL.md`, `references/milestone-workflow.md`):** mandates committing `/selcy-grill` + `/selcy-sync` updates to `context/` on `milestone/<slug>` and syncing/rebasing into `../wt-<NN>` before resuming a paused worker (`B1b`), and reminds engineers to route changes to already-implemented rules through `/selcy-sdd change`.
- **Closeout, preview persistence, and scratch-script hygiene (`selcy-orchestrator/SKILL.md`, `references/milestone-workflow.md`, `references/delegation-backends.md`, `selcy-debug/SKILL.md`):** added reminders to persist `--preview-url` via `orch-state.py update` after the first passing `probe-preview`, write throwaway debug scripts under `/tmp` / `os.tmpdir()` instead of the repo root, run a targeted distinct-model reviewer re-pass on security `blocks-close` fix commits, and update stale `## Current Phase` / `## Current Goal` tracker headers on milestone rollover.
- **Regression test (`tools/test_scripts.py`):** added `test_v250_branch_slug_lint_global_stale_and_dod_hint`.

### Changed
- **Legacy prose DoD warning (`verify-gate.py`):** expanded the `DoD gate skipped` warning with an actionable migration hint to convert prose items in `context/testing-standards.md` `## Definition of Done` to `- [ ]` checklist bullets.

## [2.4.4] - 2026-12-22

### Added
- **Atomic split / blast-radius gate for `selcy-sdd` Change Mode (`selcy-sdd/SKILL.md`, `templates/change-spec.md`, `verify-gate.py`):** mirrored explicit split triggers inside `## Change mode` Step 3 (`> 1` module/route-group rewrite, `> ~15` files, mixing schema/seed + UI deletion + E2E overhaul, `> 8` `Check When Done` items, or `> 180` lines) and added an advisory blast-radius warning in `verify-gate.py --mode pre-build` when `## Touches` exceeds `15` paths or spans `>= 4` non-meta top-level directories.
- **Committed `context/` contract-change warning (`verify-gate.py`):** `--mode post-build` now inspects committed modifications/deletions/renames under `context/` (exempting ledger/state/review files and the current feature spec) and warns on any standing contract change not named in `## Touches` or `## Blast Radius`.
- **Tracked vendor/build-artifact hygiene check (`selcy-audit/SKILL.md`):** added `git ls-files` hygiene checks in Step 1 and Step 5 (`verify` mode) to catch tracked `node_modules/`, `.next/`, `dist/`, `build/`, `out/`, `.venv/`, `target/`, `__pycache__/`, and oversized generated binaries before feature diffs begin.
- **Non-standard `*.env` warning & missing `feat-<NN>` tag surfacing (`security-scan.py`, `milestone-git.py`):** `security-scan.py` now warns on tracked `*.env` files (such as `tests/test.env`) and documents inline `selcy-ignore-secret` triage; `milestone-git.py finish` now emits `missing_feature_tags` and warnings when any completed feature lacks its `feat-<NN>`/`cp<NN>` tag.
- **Regression tests (`tools/test_scripts.py`):** added `test_v244_models_gate_reviewer_mismatch_blast_radius_and_committed_context`, `test_finish_reports_missing_feature_tags`, and `test_warns_tracked_non_dot_env_file`.

### Fixed
- **Strict pinned `## Models` & `Reviewer-Model` provenance enforcement (`verify-gate.py`, `phase-a-bootstrap.md`, `delegation-backends.md`, `selcy-orchestrator/SKILL.md`, `milestone-workflow.md`):** `pre-build` now fails on missing, blank, prose-placeholder (e.g. `host-assigned model`, `selcy-builder subagent`), or identical `build:`/`review:` values, and `post-build` fails when `Reviewer-Model:` mismatches the pinned `review:` model ID in `progress-tracker.md`; clarified that wrapper agent prompts (e.g. OpenCode `selcy.md`) must never hardcode `Reviewer-Model:` and that milestone closeout runs and triages `security-scan.py` before `milestone-git.py finish`.

## [2.4.3] - 2026-12-20

### Added
- **Optional versioned-docs check during Stage 3 stack recommendations (`selcy-sdd/interview-guide.md`):** added guidance under *How to recommend a stack honestly* to optionally check Context7 MCP or official versioned documentation (when available on the host, never mandatory) before recommending fast-moving frameworks, ORMs, or auth SDKs, and record the chosen major version in `context/architecture-context.md`.

## [2.4.2] - 2026-12-20

### Fixed
- **Phase A bootstrap command ordering (`selcy-orchestrator/references/phase-a-bootstrap.md`, `SKILL.md`):** run `milestone-git.py start` while the working tree is clean immediately after the seed commit (before `orch-state.py init`), then commit `context/.orchestrator-state.json` on `milestone/<slug>` (and after wave status updates) so `milestone-git.py` never fails on an untracked state file.
- **Unambiguous `docs/CHECK.md` compliance note requirement (`selcy-implement/SKILL.md`, `selcy-sdd/templates/feature-spec.md`):** clarified that any feature with `design/<NN>-*-ref.html` must write its compliance note and `--verify-live-css` result to `docs/CHECK.md` during Step 4 (even when `## Touches` lists only UI source files), removing the stale *"or the feature's note file"* wording and advising against listing `docs/CHECK.md` in `## Touches` across parallel UI specs.
- **Accurate `png_count` vs `live_png_count` reporting (`selcy-design/scripts/check-design-artifact.py`, `tools/test_scripts.py`):** always separate post-build live captures (`-live-`) from prototype screenshots using slug-aware segment matching (`is_live_screenshot`), preventing live captures from inflating `png_count`, masking missing prototype PNGs, reporting `live_png_count: 0` without `--check-live-screenshots`, or false-matching slugs like `delivery` or `live-feed`.

### Changed
- **Per-lens fan-out for headless CLI milestone reviews (`selcy-orchestrator/SKILL.md`, `references/delegation-backends.md`, `references/runners.md`):** codified dual-arm real-test findings (`arm-native` 4-lens parallel review vs `arm-cli` monolithic `900s` `rc=124` timeout with `2.03M` cache-read tokens) so Mode B (`cli-runner`) fans out four focused `runner.py` lens calls plus a short aggregator/probe pass instead of retrying a monolithic milestone review prompt.

## [2.4.1] - 2026-12-18

### Added
- **Four-layer anti-wipe protection for `00-project-setup` and all build commits (`verify-gate.py`, `selcy-sdd`, `selcy-implement`, `selcy-orchestrator`):**
  1. **Mandatory git seed-commit baseline (`selcy-sdd/SKILL.md`, `selcy-orchestrator/SKILL.md`, `references/phase-a-bootstrap.md`, `verify-gate.py`):** requires committing `AGENTS.md`, `context/`, and `docs/prd.md` (if present) as an initial seed commit (`chore: seed SELCy context bundle`) before running `00-project-setup` or any worker; mechanically enforced by `verify-gate.py --mode bootstrap` and `--mode pre-build` (unless `--no-git` is explicitly acknowledged).
  2. **Non-destructive temp-directory scaffold protocol (`selcy-sdd/templates/project-setup.md`, `selcy-implement/SKILL.md`):** forbids `--overwrite`, `--force`, interactive *"Remove existing files"* prompts, and root `rm -rf *` against project roots containing protected SELCy paths (`AGENTS.md`, `context/`, `design/`, `docs/`, `.git/`), mandating scaffolding into a temporary directory (`.scaffold-tmp`), stripping its nested `.git/`, merging app files without clobbering protected paths, and verifying intact contracts.
  3. **Mechanical committed & uncommitted anti-deletion gate (`selcy-orchestrator/scripts/verify-gate.py`):** `--mode post-build` now rejects both uncommitted deletions and committed deletions (`HEAD~1..HEAD`, `--claimed-commit~1..--claimed-commit`, `merge-base(main, HEAD)..HEAD` on feature/milestone branches, and `<root-commit>..HEAD` on `00-project-setup`) of any protected file under `AGENTS.md`, `context/`, `design/`, or `docs/prd.md`.
  4. **Anti-wipe regression test suite (`tools/test_scripts.py`):** added `test_seed_commit_and_anti_wipe_deletion_gates` proving seed-commit enforcement, uncommitted wipe detection, committed single- and multi-commit wipe detection on both `00-project-setup` and feature branches, and clean recovery after restore (`32/32` tests passing).

## [2.4.0] - 2026-12-18

### Added
- **Universal orchestration state, host auto-detection & preview prober (`selcy-orchestrator/scripts/orch-state.py`):** zero-dependency Python CLI managing `context/.orchestrator-state.json` (`detect`, `init`, `status`, `update`, `approve-design`, `probe-preview`) so `selcy-orchestrator` and `selcy-orchestrator-ops` run identically across **every AI coding agent** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, and Hermes) without requiring Hermes Kanban.
- **Universal delegation & Progressive Validation Packet (`selcy-orchestrator/references/delegation-backends.md`, `references/hermes-kanban-backend.md`):** separated Hermes Kanban into an optional background adapter while documenting native host subagents, CLI runners (`runner.py`), and control-plane harnesses (Orca workers, T3 Code threads) plus a mandatory post-feature **Progressive Validation Packet** (HTTP-probed preview URL, local dev login credentials, 2–4 plain-language verification steps, and Prototype-vs-Live visual evidence).
- **Mechanical `design cadence: upfront-all | per-feature` & approval enforcement (`verify-gate.py`, `selcy-sdd/interview-guide.md`, `templates/ui-context.md`):** locks whether UI prototypes are generated and approved all upfront (`/selcy-design full`) or per feature; `verify-gate.py --mode pre-build` now mechanically blocks implementation whenever `upfront-all` has incomplete/unapproved UI prototypes or a feature lacks recorded engineer approval (`orch-state.py approve-design`), while exempting `context/.orchestrator-state.json` from post-build contract-forgery checks.
- **Live CSS token-parity & live screenshot gates (`selcy-design/scripts/check-design-artifact.py`):** added `--verify-live-css <path>` (checks implemented CSS/HTML/component files against ratified prototype hex tokens and rejects unratified default indigo/violet/purple slop) and `--check-live-screenshots` (verifies `design/<NN>-*live*.png` alongside prototype captures).
- **v2.4.0 unit test suites (`tools/test_scripts.py`):** added 3 new test suites covering `orch-state.py` (including live HTTP `probe-preview`), `verify-gate.py` `upfront-all` + `design_approved` + state-file exemption, and `check-design-artifact.py --verify-live-css` / `--check-live-screenshots` (`31/31` tests passing).

### Changed
- **End-to-end single-entry `selcy-orchestrator` & universal `selcy-orchestrator-ops` (`SKILL.md`, `phase-a-bootstrap.md`, `design-and-scouts.md`, `scheduling-and-waves.md`, `milestone-workflow.md`, `README.md`, `docs/orchestrator-runbook.md`):** unified the orchestrator lifecycle from optional `/selcy-brainstorm` (PRD) and `/selcy-sdd` through UI design approval, delegated parallel waves, distinct-model milestone review, human-gated PR into `main`, and optional `/selcy-deploy`, clearly separating human-gated direct stages from isolated delegated workers.

## [2.3.0] - 2026-12-18

### Added
- **First-class Impeccable integration & no-MCP prototyping backend (`selcy-design/references/impeccable-backend.md`, `selcy-design/SKILL.md`, `check-design-artifact.py`):** integrated **[Impeccable](https://github.com/pbakaus/impeccable)** (Apache-2.0, zero-account `npx impeccable install`) as the recommended `design backend: impeccable-prototype` whenever Open Design MCP is unavailable, bridging SELCy's ratified `context/ui-context.md` tokens with Impeccable's four Surface Modes (`Operate`, `Persuade`, `Read`, `Experience`), `craft-floor.md` bans, 24 steering/critique playbooks (`polish`, `bolder`, `quieter`, `distill`, `layout`, `adapt`, `clarify`, `critique`, `audit`), and automated 63-rule `impeccable detect --json` scanning (`--with-impeccable`, `--strict-impeccable`, `--skip-impeccable`).
- **HTML table column parity, favicon, and prototype budget checks (`selcy-design/scripts/check-design-artifact.py`):** added stdlib `TableColumnAuditParser` (`table_column_mismatch`) to reject mockups where `<tbody>` rows emit more `<td>` cells than `<thead>` columns (preventing Round 5's 303px hidden-`<td>` desktop table regression from reaching `/selcy-implement`), plus `<link rel="icon">` console-404 hygiene and `> 30 KB` prototype bloat warnings.
- **Round 5 regression tests (`tools/test_scripts.py`):** added 2 new test suites verifying indented sub-bullet blocker resolution, table-column mismatch detection, favicon/size warnings, and mocked `impeccable detect --json` CLI parsing (`28/28` tests passing).

### Fixed
- **Indented sub-bullet blocker parser bug (`selcy-orchestrator/scripts/verify-gate.py`):** updated `find_unresolved_blockers()` and `count_review_findings()` to inspect top-level findings (`indent < 2`) together with their indented continuation sub-bullets (`indent >= 2`), eliminating false-positive blocker failures on `- **Resolution (<sha>):**` sub-bullets nested under already-`RESOLVED` findings while preserving detection of `OPEN — NOT RESOLVED` items.

### Changed
- **Compact prototype budget (`selcy-design/references/static-html-fallback.md`, `impeccable-backend.md`):** codified Round 5's empirical `~200–350` lines (`<= 25 KB`) budget per `-ref.html` screen (`19 KB` completed in 1 turn / `5.3 min` vs `54 KB` taking 4 turns / `24.2 min`).
- **Parallel-safe test isolation guard (`selcy-test/SKILL.md`, `selcy-implement/SKILL.md`):** explicitly forbade overwriting or mutating tracked production files under `src/` or `public/` in-place during tests (even with `after()` cleanup hooks); inject isolated temp fixture directories instead.

## [2.2.0] - 2026-12-18

### Added
- **Mechanical design artifact gate (`selcy-design/scripts/check-design-artifact.py`):** zero-dependency Python validator enforcing anti-slop HTML checks (demo JS dialogs, emoji UI icons, unratified default indigo/violet/purple palettes absent from `context/ui-context.md`, placeholder copy, generic bare CTAs, external framework CDNs in `static-html-fallback`), hex token alignment against `context/ui-context.md`, all seven required fields in `design/NN-<slug>.md`, valid `design backend:` declaration, `.png` screenshot presence (or explicit `"screenshots skipped"` disclosure), and honest `DECLINED` mode validation.
- **In-place `--screenshot-only` mode (`selcy-design/scripts/link-design-artifact.py`):** supports capturing desktop and mobile PNG screenshots directly from in-repo `design/NN-<slug>-ref.html` files for `static-html-fallback` and multi-breakpoint captures without rewriting symlinks.
- **Wave planner design-requirement signal (`selcy-orchestrator/scripts/wave-plan.py`):** emits `"needs_design": true|false` per scheduled issue (including atomic splits `02a`, `04c`) so orchestrators run `@selcy-design` + engineer approval before dispatching parallel builder worktrees.
- **Design script unit tests (`tools/test_scripts.py`):** added 3 new test suites covering `link-design-artifact.py`, `check-design-artifact.py`, `verify-gate.py` design gates, and `wave-plan.py` `needs_design` detection (`26/26` tests passing).

### Fixed
- **Self-unlink bug in `link-design-artifact.py`:** guarded against deleting the source HTML file when `resolved == link_path` (`in_place_existing` mode), making `static-html-fallback` safe when invoked on in-place `design/NN-<slug>-ref.html` files.
- **Stronger pre-build design gate (`verify-gate.py`):** rejects empty or broken-symlink `design/NN-*-ref.html` files and retired design backends, and warns when `design backend:` or `.png` screenshots are missing without disclosure.

### Changed
- **Portable Quality-Bar Gate (`selcy-design/SKILL.md`, `references/static-html-fallback.md`, `references/batch-mode-full.md`):** recognizes installed UI companion skills (`antislop*`, `ui-ux-pro-max`, or equivalents such as `impeccable`) alongside a portable built-in baseline mechanically enforced by `scripts/check-design-artifact.py`, disclosing the active quality bar transparently in `design/NN-<slug>.md`.
- **Multi-runner & parallel-wave design sync (`selcy-orchestrator/references/design-and-scouts.md`):** aligned design runner handoff rules with `../scripts/runner.py` multi-runner execution and `../scripts/wave-plan.py` pre-wave design gating.

## [2.1.2] - 2026-12-18

### Fixed
- **Blast-radius review enforcement without `testing-standards.md` (`verify-gate.py`):** `check_definition_of_done()` now always inspects `context/.reviews/*.md` for unresolved `blocks-close` findings, distinct `Reviewer-Model` provenance, and unanswered `- [ ]` checkboxes even in blast-radius `/selcy-sdd change` repos that omit `context/testing-standards.md`.
- **Structured review finding parser (`verify-gate.py`, `milestone-git.py`, `tools/benchmark_collect.py`):** replaced raw keyword regex counting (`\bblocks[- ]close\b`) with `count_review_findings()`, eliminating false-positive `B:2` / `S:1` PR-summary counts caused by tier headings (`### blocks close`) or negation prose (`"No finding reaches blocks-close severity"`), and preventing double-counting between lens sections and `## Ranked findings`.
- **Parallel wave tracker conflict auto-reconciliation (`milestone-git.py`, `6755cec`):** when two concurrent worktrees in a parallel wave both update `context/progress-tracker.md` (and zero code/spec files conflict), `merge-feature` now deterministically reconciles `## Completed`, `## Next Up`, and `## In Progress` instead of aborting on a ledger-only conflict.

### Changed
- **Brownfield entry decision rule (`selcy-orchestrator/SKILL.md`, `references/phase-a-bootstrap.md`, `selcy-audit/SKILL.md`):** codified Round 4 empirical guidance — route scoped changes (`<= 5` CRs) on existing tested codebases directly to `/selcy-sdd change` (blast-radius mode) rather than full `/selcy-audit` first, reserving full `/selcy-audit` for unfamiliar or multi-milestone (`> 5` features) repos.

## [2.1.0] - 2026-12-18

### Added
- **Mechanical parallel wave DAG planner (`selcy-orchestrator/scripts/wave-plan.py`):** parses `context/feature-specs/<NN[a-z]>-*.md` (`## Depends-On`, `## Touches`, `## Context Needed`), detects cycles, automatically serializes overlapping touched paths to eliminate merge conflicts, and outputs overlap-safe parallel worktree/subagent waves with per-worker context pointers.
- **Unresolved `blocks-close` mechanical gate (`verify-gate.py`):** fails post-build / milestone finish verification if `context/.reviews/*.md` still carries any open `blocks close` finding (even when DoD checkboxes are ticked), closing the Run 3 edge case.

### Changed
- **2-Tier Progressive Read Order in `AGENTS.md` & `selcy-implement` (`selcy-sdd/templates/agents.md`, `templates/feature-spec.md`, `templates/change-spec.md`, `selcy-implement/SKILL.md`):** replaced mandatory 13-file context loading per feature with Tier-1 always-read (`AGENTS.md`, `progress-tracker.md`, single target spec) + Tier-2 surface-routed on-demand standards (`## Context Needed`), and forbade reading prior features' `test/*.test.js` suites during implementation to eliminate late-feature context compaction spirals observed in Round 3 Run 3 (`51.6%` of billable tokens).
- **Compact Contract Budget & Atomic Issue Decomposition (`selcy-sdd/SKILL.md`, `selcy-implement/SKILL.md`, `references/scheduling-and-waves.md`):** capped standards files to concise tables (`<= 120` lines / `<= 45 KB` bundle) and lowered the atomic issue split bar to `> 8` `Check When Done` items or `> 2` disjoint surfaces (`04a-*`, `04b-*`, `04c-*`) for parallel wave dispatch.

## [2.0.2] - 2026-12-17

### Changed
- **Risk-triggered `@selcy-test` in milestone mode (`selcy-orchestrator/SKILL.md`, `references/milestone-workflow.md`):** based on Round 3 Pilot Run 2 M8 telemetry (where an unconditional uncached `@selcy-test` session consumed 51.6% of total billable tokens with +0% M7 mutation gain), independent `@selcy-test` is now triggered only when builder tests miss critical invariants, Tests lens flags a gap, or brownfield code is modified.
- **Production-scoped milestone review diff & `Reviewer-Model` gate (`selcy-check/SKILL.md`, `verify-gate.py`, `milestone-git.py`):** milestone reviews now inspect production code + migrations first (`':!test/**' ':!context/**'`) to prevent review timeouts on large test suites, stamp `Reviewer-Model: <id>` in `context/.reviews/*.md`, and mechanically fail `verify-gate.py` if `Reviewer-Model == build:` unless `--allow-same-model-review` is explicitly passed.
- **Audit-hardened security & production readiness checklists (`review-personas.md`, `security-standards.md`, `production-readiness.md`):** added CSV/spreadsheet formula injection (CWE-1236) neutralization, defensive HTTP security headers (`nosniff`, `X-Frame-Options`/CSP), `Secure` cookie + no plaintext demo credentials in HTML, body-size stream abort (`413`), and graceful `SIGINT`/`SIGTERM` shutdown.
- **OpenCode `--agent` flag support (`scripts/runner.py`):** forwards `--agent` on `opencode run` to bypass local plugin model overrides.

## [2.0.1] - 2026-12-17

### Fixed
- **Windows timeout process-tree cleanup & partial `session_id` recovery (`selcy-orchestrator/scripts/runner.py`):** replaced `subprocess.run()` with explicit `Popen` + `taskkill /F /T /PID` on Windows (process-group kill on POSIX) so timed-out delegations never leave zombie child processes burning tokens, and parsed partial NDJSON stdout on `TimeoutExpired` (`rc=124`) so interrupted builds recover their `session_id` for deterministic `--session` resume.

### Changed
- **M8 milestone-level review & DoD enforcement (`verify-gate.py`, `milestone-git.py`, `selcy-check`, `selcy-orchestrator`, `benchmark_collect.py`):** added `--review-scope {feature,milestone,defer}` and `--milestone <slug>` to `verify-gate.py`, `--defer-review` to `milestone-git.py merge-feature`, and `/selcy-check review milestone <slug>` (`context/.reviews/milestone-<slug>.md`). In milestone mode, intermediate feature merges now run fast 0-token mechanical gates while `milestone-git.py finish` enforces one consolidated distinct-model 4-lens + standing DoD review across the full milestone diff before opening the human PR.

## [2.0.0] - 2026-12-16

### Added
- **Multi-runner orchestrator adapter (`scripts/runner.py`, `references/runners.md`):** decoupled `selcy-orchestrator` from `opencode`-only execution; supports `opencode` (live-verified NDJSON + resume), `claude` (live-verified JSON + cost), `agy` (live-verified JSON + resume), plus `codex` and `gemini` adapters.
- **Milestone integration branch & PR workflow (`scripts/milestone-git.py`, `references/milestone-workflow.md`):** mechanical `start`, `feature-worktree`, gate-verified `merge-feature` (auto-aborts cleanly on conflict), and `finish` (renders PR body with spec goals, tags, review findings, DoD ratio, open debt, and human review checklist; supports local-only tags or `gh pr create`; never auto-merges to `main`).
- **Mechanical gate enforcement (`scripts/verify-gate.py`):** deterministic filesystem and git gates for `bootstrap`, `pre-build`, and `post-build` (manifest vs disk, `_stale:` markers, `## Models`, pre-build design gate, hallucinated commit detection, `context/` contract forgery detection, `--expected-branch`, `docs/CHECK.md` compliance, and standing **Definition of Done** verification).
- **Lens-based code review (`selcy-check/references/review-personas.md`):** fresh-context reviewer fan-out across Standards, Spec, Security, and Tests lenses with standing Definition of Done checklist in `testing-standards.md`.
- **Deterministic security scan & 1-page threat model (`/selcy-check security`):** zero-dependency `scripts/security-scan.py` (redacted secret scanner, tracked `.env` detection, ecosystem audit wrappers, `--write-check-md`) and `references/threat-model.md` (STRIDE table for auth/PII/payments).
- **CI workflow generator (`/selcy-deploy ci`):** `scripts/generate-ci.py` auto-detects stack commands, writes `.github/workflows/ci.yml` + optional `.github/CODEOWNERS`, and bundles portable stdlib copies of `verify-gate.py` and `security-scan.py` inside the target repository.
- **Production readiness checklists (`selcy-sdd/references/production-readiness.md`):** observability + SLO linkage, performance budgets, WCAG 2.1 AA baseline, expand/contract DB migrations, and tested-OFF feature flags wired into `context/` templates.
- **Source-driven API verification (`selcy-implement/references/source-verification.md`):** requires checking lockfile versions and local types or versioned docs before calling third-party APIs.
- **Team mode tracker & shared glossary (`selcy-sync/references/team-mode.md`, `selcy-sdd/templates/glossary.md`):** owner/branch claims, zero-conflict `context/status/*.md` drop-in files, merge-conflict union rules, optional one-way issue mirroring, domain glossary, and `wait-what` plain-language reset in `selcy-grill`.
- **Explicit static HTML design fallback (`selcy-design/references/static-html-fallback.md`):** engineer-approved degraded prototype mode when Open Design MCP is unavailable, preserving tokens, anti-slop gates, and PNG screenshots transparently.
- **Round 3 A/B benchmark protocol (`docs/benchmark-round3.md`, `tools/benchmark_collect.py`):** pre-registered comparative evaluation protocol and deterministic metrics collector.
- **CI quality suite:** `tools/lint_skills.py` (500-line budget, strict YAML, link/anchor resolution, portability, anti-drift), `tools/eval_triggers.py` + `tools/trigger_cases.json` (42/42 Tier-2 trigger accuracy, collision detection), and `tools/test_scripts.py` (14 unit tests).
- **Distribution & governance:** `CHANGELOG.md`, `CONTRIBUTING.md`, `docs/adoption-guide.md`, `plugin.json`, and `.claude-plugin/plugin.json`.

### Changed
- Split oversized `SKILL.md` files using progressive disclosure: `selcy-design` (1,260 → ~170 lines, 100% English), `selcy-orchestrator` (950 → ~208 lines), and `selcy-orchestrator-ops` (498 → 132 lines). All 14 skills stay well below 500 lines.
- Added `Common Rationalizations`, `Red Flags`, and `Verification` sections uniformly across all 14 skills.
- Upgraded `selcy-debug` Step 1 with the tight feedback-loop ladder and mandatory `<REDACTED>` secret redaction; added `metadata.invocation: explicit-preferred` guards to `selcy-deploy` and `selcy-debt`.
- Removed retired `pen.dev` backend references, hardcoded machine-specific home and Chromium revision paths, and mixed-language prose; standardized `scripts/link-skills.{mjs,ps1,sh}` with `--force`/`-Force`.

## [1.0.0] - 2026-12-01

### Added
- Initial 14-skill SELCy suite (`skills/software-engineer/` and `skills/orchestrator/`), `context/` SDD bundle templates, Open Design workflow, and `validate_skills.py` + `check_refs.py`.
