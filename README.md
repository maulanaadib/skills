# SELCy Skills

[![Version](https://img.shields.io/badge/version-2.6.2-0f172a?style=flat-square)](CHANGELOG.md)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-14%20skills-2563eb?style=flat-square)](https://agentskills.io/)
[![CI](https://img.shields.io/github/actions/workflow/status/maulanaadib/skills/validate-skills.yml?branch=main&label=CI&style=flat-square)](.github/workflows/validate-skills.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-16a34a?style=flat-square)](LICENSE)

**Spec-driven software engineering and universal build orchestration for AI coding agents.**

SELCy turns a rough product idea—or an existing codebase—into an explicit engineering contract (`AGENTS.md` + `context/`), then builds, prototypes, verifies, reviews on an independent model, tests, and ships one milestone at a time with deterministic Python gates. Built on the open [Agent Skills](https://agentskills.io/) standard for **Claude Code, OpenCode, Codex, Cursor, GitHub Copilot, Gemini CLI, Windsurf, Antigravity, Orca, T3 Code, and Hermes**.

---

## Contents

- [Why SELCy](#why-selcy)
- [Quick Start & Installation](#quick-start--installation)
- [The End-to-End Loop](#the-end-to-end-loop)
- [When to Use SELCy](#when-to-use-selcy)
- [The Fourteen Skills](#the-fourteen-skills)
- [How Each Stage Works](#how-each-stage-works)
- [Universal Orchestration (`selcy-orchestrator`)](#universal-orchestration-selcy-orchestrator)
- [Portable Role Agents](#portable-role-agents)
- [Context Bundle Layout](#context-bundle-layout)
- [Requirements & Optional Tooling](#requirements--optional-tooling)
- [Verification & CI](#verification--ci)
- [Documentation & License](#documentation--license)

---

## Why SELCy

AI coding agents fail on real products for predictable reasons: they invent unstated business rules mid-build, review their own code with the same blind spots, overwrite project contracts during scaffolding, lose state across chats, and skip live verification when unit tests are green.

SELCy separates planning, UI prototyping, implementation, verification, and cross-model review into distinct contracts enforced by zero-token scripts:

- **One interview, durable contracts:** `/selcy-sdd` settles product scope, stack, architecture boundaries, security rules, error shapes, testing standards, and data models up front into `context/` plus a 2-tier `AGENTS.md` routing map.
- **Mechanical gates over prompt promises:** `verify-gate.py`, `check-design-artifact.py`, `wave-plan.py`, `milestone-git.py`, `security-scan.py`, and `orch-state.py` block builds when specs are stale, prototypes are unapproved, review models match build models, or protected files are deleted.
- **Design-to-code parity:** `/selcy-design` defaults to `upfront-all` (`/selcy-design full`), always presents explicit backend choices (`Open Design MCP` with a 6-minute `503` circuit-breaker, **[Impeccable](https://github.com/pbakaus/impeccable)**, zero-dependency `static-html-fallback`, or `declined`), copies external HTML artifacts into Git cleanly, and checks live CSS hex tokens against ratified prototypes.
- **Four-layer anti-wipe safety:** Mandatory initial seed commit (`chore: seed SELCy context bundle`), non-destructive `.scaffold-tmp` project setup, uncommitted/committed deletion checks in `verify-gate.py`, and regression coverage prevent `00-project-setup` from wiping `AGENTS.md`, `context/`, `design/`, or `docs/`.
- **Agent-agnostic orchestration:** `/selcy-orchestrator` auto-detects your host and pipeline stage via `context/.orchestrator-state.json`, delegates isolated `../wt-<NN>` worktree waves, delivers a probed **Progressive Validation Packet** after each merged feature/wave, and stops at a human-gated PR into `main`.

---

## Quick Start & Installation

Install using [npx skills](https://github.com/vercel-labs/skills):

```bash
# Interactive install (all fourteen skills)
npx skills@latest add maulanaadib/skills

# Preview the catalog before installing
npx skills@latest add maulanaadib/skills --list
```

Target a specific AI coding client—or install across every configured client at once:

```bash
# Claude Code (installs into .claude/skills; restart Claude Code afterward)
npx skills@latest add maulanaadib/skills -a claude-code

# OpenCode, Codex, and .agents/skills-compatible clients
npx skills@latest add maulanaadib/skills -a opencode

# GitHub Copilot
npx skills@latest add maulanaadib/skills -a github-copilot

# Cursor
npx skills@latest add maulanaadib/skills -a cursor

# Install across all detected clients
npx skills@latest add maulanaadib/skills --all
```

> [!NOTE]
> **`npx skills add` installs all fourteen skills together.** Unused skills remain idle until their trigger matches.
>
> **`/` vs `@` prefix:** Examples below use `/selcy-*` (the standard convention across most clients). In OpenCode setups where `/` is reserved for harness commands (`/compact`, `/clear`), invoke the same skills with `@selcy-*`. `/selcy-orchestrator` probes the active harness once per project and reuses the working prefix automatically.

---

## The End-to-End Loop

```mermaid
flowchart LR
    Z["/selcy-brainstorm<br/>optional PRD"] --> A["/selcy-sdd<br/>greenfield bundle"]
    H["/selcy-audit<br/>existing codebase"] --> C
    K["/selcy-sdd change<br/>deliberate change"] --> C

    A --> B["/selcy-design full<br/>upfront-all default or per-feature"]
    B --> C["/selcy-implement<br/>one feature per chat"]
    C --> D["/selcy-check<br/>verify · review · security"]
    C --> E["/selcy-test<br/>spec-traced suite"]
    D --> F["/selcy-sync<br/>reconcile & drift check"]
    E --> F
    F --> B
    F --> L["/selcy-deploy<br/>optional CI & release"]

    F2["/selcy-debug<br/>root-cause fix"] -.-> C
    I["/selcy-debt<br/>record bugs & gotchas"] -.-> C
    J["/selcy-grill<br/>settle one decision"] -.-> B

    G["/selcy-orchestrator<br/>universal end-to-end manager"] ==> A
```

**Execution contract:**

- `/selcy-sdd` and `/selcy-audit` run **once** to establish the `context/` bundle; `/selcy-sdd change` runs **once per deliberate cross-surface change**.
- Everything inside the build loop runs **one feature (or change spec) per isolated chat/worktree**, coordinated by `context/progress-tracker.md` rather than chat memory.
- `/selcy-debug`, `/selcy-debt`, and `/selcy-grill` run out of band whenever needed; `/selcy-orchestrator` drives the entire lifecycle end to end while keeping human decisions interactive.

---

## When to Use SELCy

Match process ceremony to project risk:

| Situation | Recommended Path |
| --- | --- |
| Typo, copy tweak, 1-file CSS fix, throwaway spike | **Skip SELCy** — edit directly and run existing tests. |
| Production bug or urgent hotfix | **`/selcy-debug`** directly (reproduce → minimal fix → regression test). |
| One unsettled decision/missing rule in an existing repo (or without `context/`) | **`/selcy-grill`** + **`/selcy-sync`** (settles the rule into standards/`decisions/`; use **`/selcy-sdd change`** when modifying an already-implemented rule/code). |
| Deliberate multi-file change in a repo with `context/` | **`/selcy-sdd change`** (atomic split + blast radius) → `/selcy-implement` → `/selcy-check` → `/selcy-test`. |
| Existing brownfield repo with no `context/` bundle | **`/selcy-audit`** once → `/selcy-sdd change` or `/selcy-implement`. |
| Small greenfield MVP, CLI, or internal tool | **`/selcy-sdd lite`** → `/selcy-implement` per feature → `/selcy-check`. |
| Full web/mobile product, client handoff, or multi-feature build | **`/selcy-brainstorm`** *(if rough)* → **`/selcy-sdd`** → **`/selcy-design`** *(if UI)* → **`/selcy-orchestrator`** → **`/selcy-deploy`**. |

See **[docs/adoption-guide.md](docs/adoption-guide.md)** for a phased rollout plan.

---

## The Fourteen Skills

Two categories under `skills/`: **12 `software-engineer` skills** (the spec-driven development loop) and **2 `orchestrator` skills** (autonomous execution and recovery).

### Software Engineering (`skills/software-engineer/`)

| Skill | Phase | Purpose |
| --- | --- | --- |
| [`selcy-brainstorm`](skills/software-engineer/selcy-brainstorm/SKILL.md) | Pre-SDD *(optional)* | Turns a rough idea into a concrete `docs/prd.md` (problem, audience, MVP boundary, explicit non-goals) without touching `context/`. |
| [`selcy-sdd`](skills/software-engineer/selcy-sdd/SKILL.md) | Bootstrap / Change | Runs a frontier-based design-tree interview once at project start, locks `design cadence`, and generates `AGENTS.md`, `context/`, and `NN-*.md` specs. Includes `lite`, `resume`, `specs`, `context`, and `change` (blast-radius + atomic split limits) modes. |
| [`selcy-audit`](skills/software-engineer/selcy-audit/SKILL.md) | Brownfield Entry | Reverse-engineers a `context/` bundle from real source code, schemas, routes, and CI without inventing facts; includes read-only `verify` mode with `git ls-files` tracked vendor/artifact hygiene checks. |
| [`selcy-design`](skills/software-engineer/selcy-design/SKILL.md) | UI Contract | Defaults to `full` upfront batch mode (`upfront-all`; `per-feature` still supported). Always offers explicit choices across Open Design MCP (with 6-minute `503` circuit-breaker), **Impeccable** (`impeccable-prototype`), `static-html-fallback`, or `declined`. Produces Git-portable `design/NN-<slug>-ref.html`, desktop/mobile PNG captures, and `design/NN-<slug>.md`, validated by `check-design-artifact.py`. |
| [`selcy-implement`](skills/software-engineer/selcy-implement/SKILL.md) | Feature Build | Builds one feature spec per chat using `scripts/codebase-map.py` (<0.5s zero-token export map) to reuse existing helpers, gates mechanically on input coverage, defers `.png` reads until visual verification, checks live `Check When Done` criteria, updates `progress-tracker.md`, and commits cleanly. |
| [`selcy-check`](skills/software-engineer/selcy-check/SKILL.md) | Verification Gate | Never edits app code. Offers `verify` (live app check against spec), `review` / `review milestone <slug>` (distinct-model 4-lens + standing DoD review), `security` (`security-scan.py` + STRIDE threat model in `docs/CHECK.md`), and `both`. |
| [`selcy-test`](skills/software-engineer/selcy-test/SKILL.md) | Test Suite | Writes unit, component, API, and E2E tests traced directly to `## Check When Done` and `testing-standards.md`, scoped from uncommitted changes or feature commit ranges. |
| [`selcy-debug`](skills/software-engineer/selcy-debug/SKILL.md) | Investigation | Reproduces failures on demand (scratch probes under `/tmp` / `os.tmpdir()`), isolates root causes one hypothesis at a time, applies the smallest fix, and hands off a regression test. |
| [`selcy-grill`](skills/software-engineer/selcy-grill/SKILL.md) | Decision Settlement | Interviews one unsettled rule/decision across its decision tree, writes it into `context/` standards (with `_stale:` marker) or `decisions/`, and routes changes to already-implemented rules to `/selcy-sdd change`. |
| [`selcy-debt`](skills/software-engineer/selcy-debt/SKILL.md) | Debt & Gotchas | Records pre-existing bugs (owned by the feature that owns the fix) and module gotchas in `context/debt.md` without derailing the active feature chat. |
| [`selcy-sync`](skills/software-engineer/selcy-sync/SKILL.md) | Reconciliation | Reconciles `progress-tracker.md` against git/code (including `context/status/*.md` drop-ins), verifies manifest integrity, flags stale specs, and stamps global `_stale:` markers `[synced YYYY-MM-DD]` once cleared. |
| [`selcy-deploy`](skills/software-engineer/selcy-deploy/SKILL.md) | Handoff & CI | Generates GitHub Actions + `CODEOWNERS` (`/selcy-deploy ci`), audits env/secrets, routing, and rollback readiness across Dokploy, Coolify, Cloudflare, or Supabase, and writes `docs/DEPLOY.md`. |

### Orchestration (`skills/orchestrator/`)

| Skill | Role | Purpose |
| --- | --- | --- |
| [`selcy-orchestrator`](skills/orchestrator/selcy-orchestrator/SKILL.md) | End-to-End Manager | Detects host/stage via `scripts/orch-state.py`, handles human-gated stages interactively, enforces `design cadence: upfront-all \| per-feature` and pinned distinct `## Models`, dispatches parallel worktree waves (`wave-plan.py`, `milestone-git.py`), emits **Progressive Validation Packets**, runs distinct-model per-lens milestone review + targeted security re-pass + `security-scan.py` triage, and opens one PR into `main`. |
| [`selcy-orchestrator-ops`](skills/orchestrator/selcy-orchestrator-ops/SKILL.md) | On-Call Supervisor | Human-invoked diagnostics and recovery for stalled orchestration runs (universal `context/.orchestrator-state.json` or optional Hermes Kanban): turn timeouts, hallucinated commits, contract forgery, quota outages, and token spend (`session-cost.py`). |

---

## How Each Stage Works

### 1. Planning Doors (`/selcy-brainstorm`, `/selcy-sdd`, `/selcy-audit`, `/selcy-sdd change`)

- **Greenfield (`/selcy-sdd`):** Walks a dependency-aware decision tree across 14 dimensions (framing, capabilities, cross-cutting concerns, stack, architecture, security, error handling, testing, UI direction + `design cadence`, code standards, repository, deployment/CI, build approach, and ordered features) in panels of up to 4 questions with one `(recommended)` option. Supports `resume`, `lite`, `specs`, and `context`.
  - Default build approach is **Tracer Bullet** (vertical end-to-end slices); multi-phase compositions like **Facade → Tracer Bullet** are supported with explicit trade-off disclosure.
  - Before `00-project-setup` runs, SELCy requires an initial git seed commit (`chore: seed SELCy context bundle`) and mandates non-destructive scaffolding via `.scaffold-tmp` so framework initializers never overwrite `AGENTS.md`, `context/`, `design/`, or `docs/`.
- **Brownfield (`/selcy-audit`):** Surveys manifests, lockfiles, schemas, routes, auth, tests, and CI using read-only inspection; records `not evident from the repo` rather than guessing, and supports read-only `/selcy-audit verify`.
- **Deliberate Modification (`/selcy-sdd change`):** Interviews the change, computes its cross-spec **Blast Radius** (*Consequence → Concrete Solution → Prevention*), and emits a scoped `NN-change-<name>.md` spec with regression checks.

### 2. Visual Contract (`/selcy-design`)

- Triggered for any feature spec carrying a non-empty `## Design Reference` (defaults to `upfront-all` via `/selcy-design full` so all UI prototypes are approved once before coding; `per-feature` remains available for exploratory data models).
- Always presents explicit backend choices whether Open Design MCP is detected on the host or absent, recorded in `context/ui-context.md`:
  1. `open-design` / `open-design-windows` (with a 2-retry / 6-minute `503` circuit-breaker),
  2. `impeccable-prototype` (fast local HTML+CSS using **[Impeccable](https://github.com/pbakaus/impeccable)** Surface Modes + 63-rule `impeccable detect`),
  3. `static-html-fallback` (zero-dependency portable quality bar), or
  4. `declined` (build directly from spec without UI prototypes).
- Outputs Git-portable `design/NN-<slug>-ref.html` (copies external artifacts inside Git repos instead of dangling symlinks), desktop (`1360x900`) and mobile (`390x844`) PNG screenshots via `link-design-artifact.py`, and `design/NN-<slug>.md`, verified deterministically by `check-design-artifact.py` (anti-slop checks, hex token alignment, table-column `<thead>`/`<tbody>` parity, and favicon/size budgets).

### 3. Single-Feature Execution & Gates (`/selcy-implement`, `/selcy-check`, `/selcy-test`)

```bash
/selcy-implement 03      # 1. Input-coverage gate → build → Check When Done → update tracker → commit
/selcy-test              # 2. Write spec-traced tests from git diff / feature commit range
/selcy-check verify      # 3. Run the real app and prove every Check When Done item
/selcy-check review      # 4. Fresh-model lens review + standing Definition of Done
/selcy-check security    # 5. Secret/dependency scan + STRIDE threat model (auth/PII/payments)
```

- **Input Coverage Gate:** Before writing code, `/selcy-implement` maps every required output/rule to a named contract source; any gap halts as an owed decision rather than silent invention.
- **Distinct-Model Review:** `/selcy-check review` fans out Standards, Spec, Security, and Tests lenses on a model **different from the build model** (`Reviewer-Model != build`), writing ranked findings (`blocks-close`, `should-fix`, `nit`) and answered DoD items to `context/.reviews/`.

### 4. Out-of-Band Maintenance (`/selcy-debug`, `/selcy-grill`, `/selcy-debt`, `/selcy-sync`, `/selcy-deploy`)

- `/selcy-debug` enforces a strict loop: **Reproduce on demand → Localize → One hypothesis at a time → Minimal root-cause fix → Verify → Regression test** (redacting secrets as `<REDACTED>`).
- `/selcy-grill` resolves open architectural questions in-tree and updates the owning standards file before `/selcy-sync` flags impacted specs.
- `/selcy-debt` keeps feature chats focused by logging external bugs (`list`, `<module>`, `resolve <id>`, `triage`) in `context/debt.md`.
- `/selcy-sync` reconciles `progress-tracker.md` (and team `context/status/*.md` files) and detects standards-to-spec drift without rewriting specs behind the engineer's back.
- `/selcy-deploy` runs preflight checks for Dokploy, Coolify, Cloudflare, or Supabase and records operational runbooks in `docs/DEPLOY.md`.

---

## Universal Orchestration (`selcy-orchestrator`)

`/selcy-orchestrator` is the single entry-point manager for **all fourteen** skills across any supported host, documented in full in **[skills/orchestrator/selcy-orchestrator/SKILL.md](skills/orchestrator/selcy-orchestrator/SKILL.md)** and **[docs/orchestrator-runbook.md](docs/orchestrator-runbook.md)**.

### How It Runs

1. **Auto-Detect (`scripts/orch-state.py detect`):** Identifies host environment (`universal`, `orca`, `t3code`, or `hermes`), installed CLI runners (`opencode`, `claude`, `agy`, `codex`, `gemini`), UI design tooling (`open_design_detected`, `impeccable_installed`, `available_options`), `design cadence` (defaulting to `upfront-all`), and exact pipeline stage (`empty`, `prd-only`, `needs-bootstrap`, `needs-upfront-design`, `ready-for-waves`, `ready-for-milestone-review`, `ready-for-finish`).
2. **Interactive Human Gates vs. Isolated Delegation:**
   - *Direct in conversation:* `/selcy-brainstorm`, `/selcy-sdd` / `/selcy-audit` / `/selcy-sdd change`, UI prototype approval (`orch-state.py approve-design`), owed decisions, milestone PR merge, and optional `/selcy-deploy`.
   - *Delegated in `../wt-<NN>` worktrees:* `/selcy-implement <NN>`, `/selcy-debug` (up to 2 rounds on contract bugs), `/selcy-check`, `/selcy-test`, `/selcy-debt record`, and `/selcy-sync` via native subagents, Orca workers, or `scripts/runner.py`.
3. **Mechanical Wave & Gate Pipeline:**
   - `wave-plan.py` computes overlap-safe parallel waves and emits `needs_design` per feature/split.
   - `verify-gate.py --mode pre-build` enforces seed commits, valid specs, exact pinned distinct `build:`/`review:` IDs in `## Models`, and `upfront-all` / per-feature design approval before any worker starts — plus advisory warnings for oversized `## Touches` blast radius, branch-slug drift vs. spec filename, and unresolved global standards `_stale:` markers.
   - `verify-gate.py --mode post-build` blocks contract forgery, deleted protected files, `Reviewer-Model:` mismatch against pinned `review:`, unaddressed `blocks-close` findings, or unanswered DoD items (with a migration hint for legacy prose DoD) and warns on committed `context/` edits outside `## Touches` / `## Blast Radius` before `milestone-git.py merge-feature` lands work onto `milestone/<slug>`.
   - After `/selcy-grill` + `/selcy-sync` updates `context/` during an active milestone, commit those edits on `milestone/<slug>` and sync/rebase into `../wt-<NN>` before resuming paused workers (`B1b`).
4. **Progressive Validation Packet (After Every Merged Feature/Wave):**
   - Summarizes completed/remaining features and test/gate counts,
   - Verifies a live preview URL via `orch-state.py probe-preview` and persists it with `orch-state.py update --preview-url`,
   - Lists local dev login credentials (or *"No login required yet"*),
   - Provides 2–4 plain-language *"What to look for and try"* verification steps,
   - Attaches `check-design-artifact.py --verify-live-css` token-parity checks and side-by-side Prototype vs. Live desktop/mobile screenshots for UI features.
5. **Milestone Review & Human PR Stop:** Runs consolidated 4-lens + standing DoD review (fanning out per lens under headless CLI runners; `Reviewer-Model == review:` and `!= build:`), targeted distinct-model re-pass on security `blocks-close` fix commits, risk-triggered `/selcy-test`, and `security-scan.py` triage (including non-standard tracked `*.env` warnings and `selcy-ignore-secret`), refreshes stale `## Current Phase` / `## Current Goal` tracker headers, checks `missing_feature_tags`, then opens one PR (`milestone/<slug>` → `main`) via `milestone-git.py finish` and **stops for human merge**.

### Durable State & Stop Conditions

- **Default state:** `context/.orchestrator-state.json` (portable across all clients; no daemon required).
- **Optional background autopilot:** Hermes Kanban (`hermes tools enable kanban`) is supported via [hermes-kanban-backend.md](skills/orchestrator/selcy-orchestrator/references/hermes-kanban-backend.md).
- **Hard stop conditions:** Owed decisions (forwarded verbatim—never answered on your behalf), build failures after 2 debug rounds, merge conflicts, gate mismatches, or blocking review/test failures.

---

## Portable Role Agents

SELCy ships four **model-neutral** role templates under [`agents/`](agents/README.md) (`selcy`, `selcy-builder`, `selcy-reviewer`, `selcy-designer`) plus a zero-dependency Node ESM renderer ([`scripts/install-agents.mjs`](scripts/install-agents.mjs)) that installs them into each client's native format using your own local model config (`~/.config/selcy/agents.json`, copied from [`agents/agents.example.json`](agents/agents.example.json)):

| Target | User Path | Key Enforcement |
| --- | --- | --- |
| `opencode` | `~/.config/opencode/agents/<name>.md` | `variant` effort, ordered `*.env`/`*.env.*`/`*.env.example` permissions, explicit `model` required |
| `claude` | `~/.claude/agents/<name>.md` | 3 subagents (`effort`, `skills[]`, `disallowedTools: [Edit, Write]` on reviewer) |
| `codex` | `~/.codex/agents/<name>.toml` | TOML format with `sandbox_mode = "read-only"` on reviewer |
| `antigravity` | `~/.gemini/config/agents/<name>.md` | `mainAgent`/`subagent`, `model`, `effort`, `commandExecutionPolicy: sandbox`, read-only `tools` on reviewer |

```bash
node scripts/install-agents.mjs --target opencode --dry-run
node scripts/install-agents.mjs --target antigravity --scope project --project-dir /path/to/app
node scripts/install-agents.mjs --target all
```

`install-agents.mjs` refuses matching `selcy-reviewer.model` / `selcy-builder.model` values (unless `--allow-same-model-review`), never overwrites manual files missing its generated marker without `--force`, and removes only marker-tagged files on `--uninstall`.

---

## Context Bundle Layout

Generated once by `/selcy-sdd` or `/selcy-audit` and shared by every downstream skill:

```text
AGENTS.md                      # 2-tier progressive read map auto-loaded at project root
context/
  product-context.md           # Problem, users, success metrics, non-goals
  project-overview.md          # Product definition, goals, scope, feature index
  progress-tracker.md          # Current goal, status table, ## Models, session handoff
  architecture-context.md      # Stack, boundaries, storage model, invariants, env vars
  architecture-standards.md    # Architecture style, module boundaries, split triggers
  security-standards.md        # Auth, authorization, validation, secrets, compliance
  error-handling.md            # Error contract, categories, logging, observability
  testing-standards.md         # Test pyramid, priority invariants, standing Definition of Done
  data-model.md                # Canonical entities, indexes, migration rules
  ui-context.md                # Theme, palette tokens, typography, design backend & cadence
  code-standards.md            # Type strictness, conventions, file layout
  ai-workflow-rules.md         # Scoping rules, branch strategy, delivery approach
  debt.md                      # Owner-assigned pre-existing bugs & module gotchas
  .orchestrator-state.json     # Portable orchestrator state (when using /selcy-orchestrator)
  .reviews/                    # Feature & milestone 4-lens review records
  feature-specs/
    00-project-setup.md        # Non-destructive scaffold, repo seed, baseline setup
    NN-<slug>.md               # Scoped feature & change specs with Check When Done
design/
  NN-<slug>-ref.html           # Visual prototype contract + desktop/mobile .png captures
  NN-<slug>.md                 # Ratified tokens, backend metadata, and quality-bar disclosure
```

---

## Requirements & Optional Tooling

- **Required:** Any [Agent Skills client](https://agentskills.io/clients) and `git`.
- **Orchestrator & mechanical gates:** Python 3.10+ (stdlib only—zero external Python packages required).
- **UI prototyping (`/selcy-design`):**
  - **Open Design MCP** (`open-design` / `open-design-windows`), or
  - **[Impeccable](https://github.com/pbakaus/impeccable)** (`npx impeccable install`, Apache-2.0, zero account) for `impeccable-prototype` + 63-rule `impeccable detect`, or
  - Zero-dependency `static-html-fallback` built into SELCy.

---

## Verification & CI

Five read-only scripts in `tools/` validate every skill, link, trigger, and helper script (plus `benchmark_collect.py` for the protocol in [docs/benchmark-round3.md](docs/benchmark-round3.md)). None of `tools/` is installed into user projects.

```bash
python tools/validate_skills.py   # Validates all 14 SKILL.md files against the Agent Skills schema
python tools/check_refs.py        # Verifies every /selcy-* and @selcy-* cross-reference resolves
python tools/lint_skills.py       # Checks YAML safety, <500-line budgets, links, anchors & anti-drift
python tools/eval_triggers.py     # Deterministic TF-IDF trigger routing & collision evaluation
python tools/test_scripts.py      # Unit tests for orch-state, verify-gate, milestone-git, runner, design gates & install-agents
```

Every push and pull request touching `skills/`, `tools/`, `docs/`, or `README.md` runs all five suites in **[.github/workflows/validate-skills.yml](.github/workflows/validate-skills.yml)**.

---

## Documentation & License

- **[Changelog](CHANGELOG.md)** — Release history (`v2.6.2` milestone context-diff fix, `design_session_id` tracking & live-audit guardrails, `v2.6.1` upfront-all design default, explicit backend choices, `codebase-map.py` & real-case fixes, `v2.6.0` portable role agents & installer, `v2.5.0` stale/worktree/closeout hardening, `v2.4.4` split & Models/provenance gates, `v2.4.3` optional versioned-docs check, `v2.4.2` Phase A ordering & per-lens CLI fan-out, `v2.4.1` anti-wipe gates, `v2.4.0` universal orchestrator, `v2.3.0` Impeccable integration)
- **[Orchestrator Runbook](docs/orchestrator-runbook.md)** — End-to-end orchestration setup and delegation adapters
- **[Adoption Guide](docs/adoption-guide.md)** — Three-stage team rollout guide
- **[Benchmark Protocol](docs/benchmark-round3.md)** — Controlled A/B evaluation harness
- **[Contributing](CONTRIBUTING.md)** — Skill authoring standards and pre-commit checklist
- **[License](LICENSE)** — MIT
