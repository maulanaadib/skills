# skills

A collection of [Agent Skills](https://agentskills.io/) for spec-driven development and build automation, built for any AI coding agent.

One repo, two categories. `skills/software-engineer/` holds the spec-driven loop: interview once, then build one feature per chat. `skills/orchestrator/` holds the automation that drives that loop unattended. They are independent — use only the ones a change needs.

Before the doors: `/selcy-brainstorm` turns a feeling into a PRD. It runs when the idea is still too vague to survive the interview — it writes `docs/prd.md`, nothing else, and it never touches `context/`.

The loop has three doors. `/selcy-sdd` is the greenfield one: empty directory, you answer the questions, it writes the bundle. `/selcy-audit` is the brownfield one: the code already exists, it reads the code and writes the bundle from what the code actually says. `/selcy-sdd change` is the modification one: the bundle already exists and you want to change the project deliberately, including core internals. Same bundle, same downstream skills. Three further skills run out of band on a living project: `/selcy-grill` settles one open decision, `/selcy-debt` records a finding that outlives the chat that found it, and `/selcy-debug` fixes what is broken. `/selcy-deploy` sits at the handoff boundary, after the loop: it runs preflight and writes `docs/DEPLOY.md` so the next deploy does not rediscover what this one paid for.

## The loop

```mermaid
flowchart LR
    A["/selcy-sdd<br/>once at start"] --> B["/selcy-design<br/>one feature UI"]
    A --> B2["/selcy-design full<br/>all features, once, upfront"]
    B2 --> C["/selcy-implement<br/>one feature"]
    B --> C["/selcy-implement<br/>one feature"]
    H["/selcy-audit<br/>once on existing code"] --> C
    K["/selcy-sdd change<br/>one deliberate change"] --> C
    C --> D["/selcy-check<br/>before close"]
    C --> E["/selcy-test<br/>after build"]
    D --> F["/selcy-sync<br/>after edit or land"]
    E --> F
    F --> B

    F2["/selcy-debug<br/>anytime it breaks"] -.-> C
    I["/selcy-debt<br/>record what outlives the chat"] -.-> C
    J["/selcy-grill<br/>settle one decision"] -.-> B

    G["/selcy-orchestrator<br/>drives the whole loop"] ==> B
```

ParallelCapable: features whose specs declare `Depends-On: none` (or whose
dependencies have all landed) run concurrently — see **Scheduling** in
`selcy-orchestrator`.

Two UI prototyping cadences. The recommended default is **upfront-all (`/selcy-design full`)**: design every UI feature's screens in one warm pass before any build, review and approve the whole surface once, and let implementation waves run uninterrupted. The alternative is **per-feature (`/selcy-design NN`)** right before `/selcy-implement NN`, reserved for exploratory projects whose data model is expected to reshape mid-build. Both modes always present explicit prototyping backend choices (`open-design` / `open-design-windows`, local **[Impeccable](https://github.com/pbakaus/impeccable)** `impeccable-prototype`, zero-dependency `static-html-fallback`, or `declined`) whether Open Design MCP is detected on the host or absent.

Read it as a contract: `/selcy-sdd` or `/selcy-audit` runs **once** and writes the spec bundle. `/selcy-sdd change` runs **once per deliberate change** and writes one change spec. Everything after that runs **per feature**, in its own new chat. `/selcy-debug`, `/selcy-debt`, and `/selcy-grill` run anytime, out of band. `/selcy-orchestrator` replaces the human in the per-feature loop, once, after you approve the plan.

## When to use SELCy — and when not to

Match process weight to the actual risk of the work. Running the full 14-skill loop on a one-line fix is wasted ceremony; skipping contracts on a multi-feature product with auth and payments causes expensive rework.

| Situation | Recommended Path |
| --- | --- |
| Typo, copy tweak, 1-file CSS fix, throwaway spike | **Do not use SELCy** — edit directly and run the existing tests. |
| Production bug or urgent hotfix | **`/selcy-debug`** directly (tight feedback loop → minimal fix → regression test). Skip `/selcy-sdd`. |
| One open design decision on a living codebase | **`/selcy-grill`** (writes decision to `context/` or `decisions/INDEX.md`; use `"wait, what?"` anytime for a plain-language reset). |
| Deliberate multi-file change in a repo with `context/` | **`/selcy-sdd change`** → `/selcy-implement` → `/selcy-check` → `/selcy-test`. |
| Existing brownfield repo with no `context/` bundle | **`/selcy-audit`** once → then `/selcy-sdd change` or `/selcy-implement`. |
| Small greenfield MVP, CLI, or internal tool | **`/selcy-sdd lite`** → `/selcy-implement` per feature → `/selcy-check`. |
| Full web/mobile product, client handoff, or 2–8 person team | **`/selcy-brainstorm`** (if vague) → **`/selcy-sdd`** → **`/selcy-design`** (if UI) → **`/selcy-orchestrator`** (milestone branch + PR into `main`) → **`/selcy-deploy`**. |

See **[docs/adoption-guide.md](docs/adoption-guide.md)** for a three-stage rollout plan, **[CHANGELOG.md](CHANGELOG.md)** for release history, and **[CONTRIBUTING.md](CONTRIBUTING.md)** for skill authoring rules.

## The skills

One skill per phase. Run only the ones a change needs.

| Skill | Category | What it does |
| --- | --- | --- |
| `selcy-brainstorm` | software-engineer | Run `/selcy-brainstorm` before `/selcy-sdd`, when the idea is still a feeling. Interviews you until the vague idea is a clear PRD — problem, audience, MVP boundary, what is explicitly out — and writes `docs/prd.md`. It does not touch `context/`; its output is the input to the `/selcy-sdd` interview, not a substitute for it. |
| `selcy-sdd` | software-engineer | Run `/selcy-sdd` once at project start. Interviews you in structured rounds (product, stack, architecture shape, security, error handling, testing, deployment, **design first vs build directly**), then batch generates the whole spec-driven development context bundle plus numbered feature specs. Safe to resume in a new chat. `/selcy-sdd change` is the modification door: interviews a deliberate change, computes its blast radius, and writes one change spec. |
| `selcy-audit` | software-engineer | Run `/selcy-audit` once on a codebase that already exists and has no context bundle. Reads the real code and reverse-engineers the same bundle from it, so the rest of the loop works on a project you did not start from scratch. Observes, never invents. |
| `selcy-design` | software-engineer | Run `/selcy-design full` once upfront before coding (recommended default `design cadence: upfront-all`) — or `/selcy-design NN` under `per-feature` cadence — for UI specs carrying `## Design Reference`. Detects host backends and always offers explicit choices across Open Design MCP (`open-design` / `open-design-windows`, with a 6-minute `503` circuit-breaker), **[Impeccable](https://github.com/pbakaus/impeccable)** (`impeccable-prototype` — fast local HTML+CSS + 63-rule `impeccable detect` WCAG AA audit), or zero-dependency `static-html-fallback`, recorded in `context/ui-context.md`. Produces Git-portable `design/NN-<slug>-ref.html`, desktop/mobile PNG screenshots (`link-design-artifact.py`), and `design/NN-<slug>.md`, enforced mechanically by `check-design-artifact.py`. |
| `selcy-implement` | software-engineer | Run `/selcy-implement` to build one feature spec into working code. Runs `scripts/codebase-map.py` (<0.5s zero-token export map) to reuse existing project helpers without duplicate boilerplate, gates mechanically on input coverage so nothing load bearing is invented mid build, builds to the standards and `-ref.html` visual contract (deferring `.png` reads until visual verification), runs `Check When Done`, updates `progress-tracker.md`, and commits. One feature per chat. |
| `selcy-check` | software-engineer | Run `/selcy-check` before closing a feature. `verify` runs the real app and proves the feature behaves per its spec; `review` fans out lens reviewers on a fresh model and answers the standing Definition of Done; `security` runs deterministic secret/dependency scanning (`security-scan.py`) plus a one-page STRIDE threat model for auth/PII/money surfaces. Never edits application code. |
| `selcy-test` | software-engineer | Run `/selcy-test` after `/selcy-implement` builds a feature. Scopes from the feature's committed range (tag first, then the range since it went In Progress) so it still works after the builder has committed, reads the testing standards to know what must be covered first, and picks the right strategy per file. Saves the framework choice so it never asks twice. |
| `selcy-deploy` | software-engineer | Run `/selcy-deploy` when deploying, generating CI (`/selcy-deploy ci` via `generate-ci.py` + `CODEOWNERS` + portable gate scripts), or handing off a project across Dokploy, Coolify, Cloudflare Pages/Workers/Tunnels, or Supabase Edge Functions. Audits build-time env vars vs CI secrets, Traefik/CORS/custom-domain routing, production readiness targets, and rollback readiness, then writes `docs/DEPLOY.md`. |
| `selcy-debug` | software-engineer | Run `/selcy-debug` when something is broken. Reproduces the bug on demand, narrows it to the smallest failing surface, fixes the root cause with the smallest change, and hands a regression test to `/selcy-test`. |
| `selcy-grill` | software-engineer | Run `/selcy-grill` before a change whose design is still open. Interviews you across the design tree, one round at a time, until every branch is resolved, then writes the decision to the standards file that owns it. The interview primitive behind `/selcy-sdd`, usable on its own. |
| `selcy-debt` | software-engineer | Run `/selcy-debt` when you find a bug that is not yours, or learn a gotcha the next chat needs. Records pre-existing bugs with the feature that owns them and per-module gotchas in `context/debt.md`, so the current chat stays clean and the finding has a home. Never fixes anything. |
| `selcy-sync` | software-engineer | Run `/selcy-sync` after you edit a context file by hand, or after a feature lands. Reconciles progress-tracker.md against the repo (including team-mode `context/status/*.md` drop-in files), verifies the manifest against disk, detects standards-to-spec drift, and flags stale specs without rewriting them. |
| `selcy-orchestrator` | orchestrator | Universal end-to-end manager for **any AI coding agent** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes). Auto-detects host and pipeline stage (`scripts/orch-state.py`), runs human-gated stages interactively (optional `/selcy-brainstorm`, `/selcy-sdd`, design approval, optional `/selcy-deploy`), enforces `design cadence: upfront-all \| per-feature` mechanically, delegates isolated worktree waves (`scripts/milestone-git.py`, `scripts/wave-plan.py`) via native subagents, Orca workers, or `scripts/runner.py`, delivers a probed **Progressive Validation Packet** after every feature/wave, runs distinct-model milestone review + live CSS token parity, and stops at one human PR into `main`. Uses `context/.orchestrator-state.json` by default; Hermes Kanban is an optional background adapter. |
| `selcy-orchestrator-ops` | orchestrator | Human-invoked on-call supervisor for stalled `selcy-orchestrator` runs — works with both universal `context/.orchestrator-state.json` state (any AI agent) and optional Hermes Kanban boards. Diagnoses turn-budget timeouts, hallucinated commits, builder `context/` contract forgery, quota outages, and token spend (`scripts/session-cost.py`) without ever editing application code or answering owed decisions. |

---

## Install

Uses [npx skills](https://github.com/vercel-labs/skills).

**Stable — `maulanaadib/skills`:** the settled, tested release.

```bash
npx skills@latest add maulanaadib/skills
```

**Beta — `selcy-ai/skills`:** the development repo. Newer (Open Design MCP design worker plus the all-in design pass, prefix-aware orchestrator, parallel waves), but not yet proven stable — expect changes without notice. Only use this if you want the bleeding edge.

```bash
npx skills@latest add selcy-ai/skills
```

List what is inside before installing:

```bash
npx skills@latest add maulanaadib/skills --list
npx skills@latest add selcy-ai/skills --list
```

**One trade-off to know.** `npx skills add` copies every skill in the repo, so each agent receives all fourteen even if it will only use a few. The unused ones sit idle; a skill never loads unless its trigger fires. This is the cost of keeping unrelated skills in one repo instead of one repo per skill.

All fourteen skills — including `/selcy-orchestrator` and `/selcy-orchestrator-ops` — now work out of the box on **any AI coding agent** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes) using portable JSON state (`context/.orchestrator-state.json` via `scripts/orch-state.py`). Hermes Kanban (`hermes tools enable kanban`) is purely an **optional background autopilot adapter** if you want 60-second unattended ticks inside Hermes. Full walkthrough: **[docs/orchestrator-runbook.md](docs/orchestrator-runbook.md)**.

**`@` or `/`?** This README writes skill invocations as `/selcy-implement` because that is the convention most coding agents use. OpenCode, in the configuration where `/` is reserved for harness commands (`/compact`, `/clear`), loads skills with `@` instead. Both are the same skill, one character different. `/selcy-orchestrator` detects which prefix the harness inside `opencode run` actually loads, **once per project**, records it durably (card comment, card metadata, `context/progress-tracker.md`), and reuses it for every delegation after that — build, resume, review, test, every feature. It never tries both, never invents a third form, and if detection returns nothing it blocks and asks you rather than guessing.

---

## How to use each skill

### `/selcy-sdd` — the bootstrap

**Run once, at project start.** Never again for the same project.

It interviews you across every dimension a builder would otherwise invent, in batched decision panels of up to 4 questions each. Every panel has exactly one `(recommended)` option with a one line why, so you can override or accept. Then it writes the whole bundle in one pass.

The interview works a **design tree**, not a checklist. Every decision branches into the decisions that hang off it. Each round asks the whole **frontier**: every question whose prerequisites are already settled, so you are never asked something that hinges on an answer it has not heard yet. A question that depends on another question still open belongs to a later round. The stages are the dimensions the tree must eventually cover, not a script: ask what is ready, not what is next.

The interview stages:

| Stage | What it settles |
| --- | --- |
| 0. Framing | Product name, doc language, MVP boundary, audience, monetization, success metric, hard constraints |
| 1. Capabilities | Auth, payments, search, realtime, and 8 more. In this build or deferred? |
| 2. Cross cutting | SEO, performance, analytics, accessibility, legal and compliance |
| 3. Stack | Language, framework, database, ORM, auth, storage, hosting, testing |
| 3b. Architecture shape | Monolith vs microservices, module boundaries, split triggers, dependency direction |
| 3c. Security | Auth and session, authorization model, input validation, secrets, compliance scope, data protection |
| 3d. Error handling | Error response shape, error categories, logging, observability, user facing errors |
| 3e. Testing | Runners, test pyramid, what is tested first, definition of done |
| 4. UI direction | Theme mode, color direction, typography, component foundation, prototyping backend choice, design cadence (`upfront-all` default) |
| 5. Code standards | Type strictness, file organization, testing strategy, git workflow |
| 5b. Repository | GitHub repo URL, branch strategy, commit cadence |
| 5c. Deployment and CI | Deploy target, trigger, CI checks, env var convention |
| 6. Approach and tier | Build approach, workflow tier |
| 7. Features | The ordered feature list, each with intent and done-when |

Two rules about the interview:

- **It is complete when every dimension is answered, inferred with the inference stated back to you, or marked not applicable with a reason.** A short interview is a red flag. A real project spans many dimensions.
- **It ends with one confirmation round**: the full plan shown back for approval. Only after you approve does generation start.

**Commands:**

```bash
/selcy-sdd              # fresh: full interview, then generate everything
/selcy-sdd resume       # continue after a chat died mid-interview
/selcy-sdd specs        # regenerate every feature spec from current state
/selcy-sdd specs 04-debt-entry   # regenerate or add one feature spec only
/selcy-sdd context      # regenerate only the context files plus the root AGENTS.md
/selcy-sdd change       # the modification door: interview a change, blast radius, one change spec
```

**What it writes:**

```text
AGENTS.md                    # the read order, at the PROJECT ROOT, where agents auto-load it
context/
  product-context.md         # the why: problem, users, success metrics, non goals
  project-overview.md        # the what: product definition, goals, features, scope
  progress-tracker.md        # current phase, completed work, open questions, next steps
  architecture-context.md    # stack, system boundaries, storage model, invariants, env vars
  architecture-standards.md  # architecture style, module boundaries, when to split
  security-standards.md      # auth, authorization, validation, secrets, compliance
  error-handling.md          # error contract, logging, observability
  testing-standards.md       # test pyramid, what is tested first, definition of done
  data-model.md              # canonical entities, indexes, migration rules
  ui-context.md              # theme, colors, typography, component conventions, design reference
  code-standards.md          # implementation rules and conventions
  ai-workflow-rules.md       # development workflow, scoping rules, delivery approach
  feature-specs/
    00-project-setup.md      # scaffold, boilerplate cleanup, repo, first deploy
    NN-name.md               # one per feature
  .sdd-state.md              # resume state, internal, dot prefixed
```

**The two rules the whole bundle is shaped for:**

- **One feature spec per chat.** Never two. This is what keeps a mistake in one chat from touching the others, and what makes each chat cheap to throw away and redo.
- **Progress lives in `progress-tracker.md`, never in chat memory.** If it is not written to that file, the next chat does not know it happened.

**Three things make it work on a project that is not greenfield in every dimension:**

- **A design you already decided is not re-asked.** If `ui-context.md` exists, the interview skips the UI stage entirely and reads it back. If you bring a design reference (a `design.md`, a screenshot, a repo you want the UI to feel like), the skill extracts the color, typography, and radius scale from it and writes them into `ui-context.md` with a pointer back at the file, then asks only what the reference cannot answer — the component foundation, which is an implementation decision. Bring the reference you already have; the interview fills the gaps around it.
- **The build approach is a sequence, not a single pick.** The four approaches (Tracer Bullet, Skateboard, Facade, Journey) compose. **The default is Tracer Bullet alone** — vertical slices, each feature end to end, which is what the invoice-me project did. A sequence is a different goal, not a better default. **Facade then Tracer Bullet** is the one to reach for when the engineer wants to validate the product before investing in a backend: build the whole frontend on dummy data so you can click through, then fill each feature in vertically. Say the cost plainly — the UI is not built twice, but the data layer is: a mock layer gets written and thrown away, and the real data invalidates assumptions the mock hid (shape, nullability, pagination, latency, error states), so the same UI files get touched again.
- **A spec that is too thin fails the same way as one that is too big.** Every feature spec carries named data (entities, fields, migration), named services and surfaces, named permissions and boundaries, honest placeholders for anything that depends on a later feature, a `## Scope Limits` section with at least one deferred item, and a `## Check When Done` where every item is verifiable by running something. Below that floor, the builder invents the contract mid build, and whatever it guesses becomes the contract the next feature inherits.

### `/selcy-audit` — the brownfield door

**Run once, on a codebase that already exists and has no `context/` bundle.** The counterpart of `/selcy-sdd` for a project you did not start from scratch: inherited, maintained, legacy, or your own project from before this loop.

`/selcy-sdd` interviews you and writes the bundle from your answers. `/selcy-audit` reads the code and writes the bundle from **what the code actually says**. Same output shape, opposite direction, so every downstream skill works unchanged.

**Commands:**

```bash
/selcy-audit              # full audit: read the repo, write the bundle, report the gaps
/selcy-audit verify       # read only: compare an existing bundle against the repo
/selcy-audit data-model   # re-audit one context file only
```

**The one rule that makes it safe: the code is the source of truth, not you, and not the engineer.** Anything the manifest, the lockfile, the config, the migrations, the schema, or the tests can tell you, you read. Only what no file can answer becomes a question, and only after you have looked. If nothing in the repo settles a field, it is written as `not evident from the repo` and reported as a gap.

A bundle with honest gaps is a map with blank spots. A bundle with invented facts is a map with wrong roads. Only one of them gets you lost.

**What it does, in order:**

1. Surveys the whole repo before writing anything — manifest and lockfile, framework config, migrations and schema, auth config, route tree, test config, CI, Dockerfile, `.env.example`, existing docs, and `git log`. Sub-agents do the heavy reading, because a large codebase is more than one context window.
2. Writes the same files `/selcy-sdd` writes, in the same shape, quoting the source of every fact. It writes the code as it is, not as it should be: inconsistent error handling is recorded as inconsistent, because that is what a builder is actually working with.
3. Asks one batched panel of only what the code cannot answer — usually product intent, and decisions the code deliberately punted on.
4. Reports the bundle, the gaps, and the findings. Findings are candidates for `/selcy-debt`.

**`verify` mode is read only.** It compares an existing bundle against the code and reports three kinds of disagreement: **stale** (the bundle names something the code no longer has), **missing** (the code has something the bundle never recorded), and **wrong** (both name it, they disagree). It never edits; `/selcy-sync` acts on the report.

It never invents a fact to fill a gap, never overwrites a bundle or a hand-written file without asking, and never fixes the findings it surfaces.

### `/selcy-sdd change` — the modification door

**Run once per deliberate change, on a project that already has a bundle.** Yours after the first build, or a repo you cloned and want to change freely — content, UI, endpoints, database, backend, core internals.

`/selcy-audit` reads the code and writes the bundle from it. `/selcy-grill` settles one decision and writes one line to a standards file. Neither plans a change that spans surfaces, and neither looks ahead to what the change will break. That is what this mode is for.

**The freedom is in choosing the target, not in how it executes.** You may name anything in the repo, including core internals. What keeps that safe is not a smaller scope — it is knowing what else the change will hit before you touch it.

```bash
/selcy-sdd change
```

**What it does, in order:**

1. **Interviews the change**, using the `/selcy-grill` discipline: design tree, rounds, the whole frontier per round, every question a panel with one `(recommended)`. The consequences arrive as branches of the tree — a change that touches auth also touches the session store, the middleware, and every route that reads the session, and each of those is a question: *keep it, change it, or break it?*
2. **Computes the blast radius.** For each surface the change touches, it checks it against every bundle file and every feature spec that names it. **Every item carries three things, and an item missing any of them is not finished:**
   - **Consequence** — what the change does to that surface, with the file and section.
   - **Solution** — the concrete step that keeps the repo working: a command (`/selcy-sdd specs 03-customers-projects`, `/selcy-sync`) or a named edit. Not a principle — a step you can run.
   - **Prevention** — what to do **before** the change. When the blast radius touches a surface with no test coverage, it says so and recommends `/selcy-test` for that surface **before** the change, not after.
3. **Writes one change spec**, `context/feature-specs/NN-change-<name>.md`, with everything a feature spec carries plus two sections a change owns: `## What This Changes` (status quo → new state, per surface) and `## Blast Radius`. **Its `## Check When Done` must include at least one item that proves existing behavior still works** — that is what lets `/selcy-check verify` catch a regression without any change to that skill.

**One change per spec, one spec per chat.** The same rule as features. A change that touches three surfaces is three change specs, each in its own chat, so a mistake in one never reaches the others. You may change anything you like, as many times as you like — just not all at once.

It works on a bundle from `/selcy-audit` the same as one from `/selcy-sdd`; it reads the bundle, not the resume state. It never runs without a bundle, never writes a change spec whose blast radius has an item with no solution, and never edits a standards file itself — that is `/selcy-grill`, followed by `/selcy-sync`.

### `/selcy-implement` — the builder

**Run once per feature, in a new chat.**

It turns one feature spec into working code. Nothing else in the bundle is in scope for that chat.

**Commands:**

```bash
/selcy-implement              # build the current feature (from progress-tracker.md)
/selcy-implement 04           # build feature 04, matched on the number prefix
/selcy-implement debt-entry   # build it, matched on a name fragment
/selcy-implement rework 02    # rebuild a feature already marked Completed (asks first)
```

**What it does, in order:**

1. Reads `progress-tracker.md`, resolves the feature, says which one and how.
2. Runs `scripts/codebase-map.py` (<0.5s zero-token symbol map of existing exports), reads `AGENTS.md` at the project root (2-tier progressive routing map), `context/progress-tracker.md`, the **one** target feature/issue spec, and **only** the Tier-2 standards files named in its `## Context Needed` (skipping unrelated standards and other features' test suites to stay fast and avoid context compaction). It never reads other feature specs.
3. **The input coverage gate.** Before writing any code, it enumerates every value the build must produce and checks each against the bundle for a named source. Any required value with no named source is an owed decision, and it stops and asks rather than inventing.
4. Builds, treating the standards files as contracts and verifying non-trivial third-party APIs against the installed version's types or versioned docs (never from memory). A feature may add to standards, never relax them. If a spec contradicts a standards file, the standards file wins.
5. Runs the spec's `## Check When Done`, then lint, typecheck, and tests.
6. Updates `progress-tracker.md` per the spec's `## Progress Tracker` section.
7. Commits per the spec's `## Commit and Push` section. The branch is written, not asked: milestone mode → `feat/<NN>-<slug>` off `milestone/<id>-<slug>` (recommended default, stopping at one PR per milestone into `main`); feature branches → the named branch; trunk-based on `main` → `main`. The panel only appears when the bundle names no branch strategy at all.

**The gate is the point.** A build model rationalizes a real decision as "just wiring" and waves it through. The gate is mechanical, not intuitive: enumerate the values, check each against the bundle. That is what stops a builder from inventing a money rule or a permission model mid feature.

**The branch is settled at planning time, not build time.** Stage 5b asked it once. If the spec asked it again per feature, an unattended build would block on every feature waiting for an answer the engineer already gave. To commit one feature somewhere else, edit that feature's spec.

### `/selcy-check` — the gate before done

**Run before you call a feature done.**

Green tests do not close a feature. A test suite proves the code does what the tests say; `verify` proves the tests say what the spec says.

**Commands:**

```bash
/selcy-check             # no mode word → it shows the options and stops, never guesses
/selcy-check verify      # run the real app, prove it against the spec
/selcy-check review      # fresh model lens review of a feature diff + standing DoD
/selcy-check review milestone <slug>  # consolidated 4-lens + DoD review across a milestone branch
/selcy-check security    # secret scan, tracked .env check, dep audit, and 1-page STRIDE threat model
/selcy-check both        # verify first, then offer review
```

**`verify` mode** runs the real app, not a mock or a dry run. For each `## Check When Done` item it exercises the behavior and reports pass or fail with what it actually observed. "Should work" is not a result. It also checks the surfaces the spec names that no checklist item covers: a page that must render, a state the spec lists (loading, empty, error, success).

**`review` mode** fans out one reviewer per lens (Standards and Spec always; Security and Tests when the diff touches that surface), each on a **different model than the one that wrote the code** and in a fresh context, because a model reviewing its own output shares its own blind spots. Findings are ranked by severity (blocks close, should fix before close, nit) and written to `context/.reviews/<feature>.md` — or `context/.reviews/milestone-<slug>.md` when invoked as `/selcy-check review milestone <slug>` across an integrated milestone branch. Findings that contradict a standards file the code correctly follows are dropped: the standards file is the contract, not the reviewer's taste. The same review file also answers the project's standing **Definition of Done** (a checklist in `testing-standards.md`) item by item, and `verify-gate.py` (or `milestone-git.py finish`) fails when an item is left unanswered.

**`security` mode** runs `scripts/security-scan.py` (built-in secret scanner with `<REDACTED>` output, tracked `.env` check, and ecosystem dependency audit) and, when the feature touches auth, PII, payments, uploads, or webhooks, records a one-page STRIDE threat model in `docs/CHECK.md` (routing out-of-scope gaps to `context/debt.md`).

**All modes never edit application code** and never mark a feature Completed. A failure points at `/selcy-debug` if it is a bug, or `/selcy-implement` if it is work the feature still owes.

### `/selcy-test` — the test suite

**Run after `/selcy-implement` builds a feature.**

A senior test engineer writing the suite the code deserves. Test what a caller relies on and what would actually break someone, not lines for a coverage number.

**Commands:**

```bash
/selcy-test              # scopes from uncommitted changes or the feature's committed range
```

**What it does, in order:**

1. Reads `context/testing-standards.md` first, because that file already decided what this project must test first (anything doing money, auth, or permissions), which runners to use, and what done means. It does not rederive those choices per feature.
2. Determines scope from git without asking a scope question: uncommitted changes first (when the build is still open), falling back to the feature's committed range (`feat-<NN>` tag first, then previous tag to `HEAD`, then commits since the feature went In Progress) so it still works after `/selcy-implement` has committed, and finally filesystem mtimes on a repo-less project. More than 15 files → it asks whether to scope to the feature's own area.
3. Classifies each changed file and picks the right strategy:

   | File type | Strategy |
   | --- | --- |
   | Pure logic (utils, money, timezone) | Unit tests, and the edge cases are the point: zero, negative, boundary, rounding, overflow, timezone boundaries |
   | Component (UI) | Render it, assert on its states (loading, empty, error, success), keyboard interaction where it owns any |
   | API route or server action | Call it, assert the response shape `error-handling.md` defines, cover the error categories it lists |
   | Page or flow | E2E or integration test of the whole path; the only place an E2E runner earns its cost |

4. Traces each test to a `## Check When Done` item or a standards file requirement. A test with no traceable source is either scope creep or a sign the spec missed something; it says which.
5. Writes the tests next to the code, following the project's existing test layout.
6. Runs the suite, or hands back the exact commands.

It saves your framework choice to `test-preferences.json` so it never asks twice. It never fixes application code: a red test is a report, not a repair. It also refuses to write tests that lock in scaffolding the feature was never meant to make real.

### `/selcy-debug` — the investigator

**Run anytime something is broken.** Out of band, no feature context needed.

A bug is a case to be proven, not a guess to be patched. It runs a disciplined loop: reproduce → localize → hypothesize one at a time → fix the root cause → verify → hand off a regression test.

**Commands:**

```bash
/selcy-debug
```

**How to report a bug to it.** It needs three things, and the better you give it, the faster it converges:

```bash
/selcy-debug

Observed: paying 15000 toward a 10000 debt succeeds and leaves a -5000 balance
Expected: rejected. Spec 05-debt-payment.md "Invariants" states
          "Total payments must never exceed debt.amountCents"
Reproducible: log in → open customer detail → record a 15000 payment
              on a debt whose remaining balance is 10000. Happens every time.
```

| Field | What it wants |
| --- | --- |
| **Observed** | The exact error, stack trace, wrong output, or screenshot |
| **Expected** | What should happen, **and the source that says so**: a spec section, a standards file, or a `Check When Done` item |
| **Reproducible** | The exact steps that trigger it, every time or intermittently |

Naming the source in **Expected** matters. If no source names the expected behavior, that is an owed decision and the bug is partly a spec gap; it says so rather than patching around it.

**The loop it runs:**

1. **Build a tight feedback loop (reproduce on demand)** before anything else — failing test, HTTP/CLI probe, browser repro, or `git bisect` — redacting any secrets/tokens/headers with `<REDACTED>` before quoting or logging. If it cannot reproduce, it asks for the missing detail instead of guessing at a fix.
2. **Localize** to the smallest failing surface: the whole app, the feature, the module, the function, the line.
3. **Hypothesize, one at a time.** It forms one hypothesis, designs the cheapest test that would confirm or reject it, runs it. Rejected is real progress. It never holds two hypotheses at once, and never fixes before one is confirmed.
4. **Fix the root cause** with the smallest change. Not the symptom: if the cause is a missing validation, the fix adds the validation, it does not catch the resulting error downstream. One change, then verify.
5. **Verify** both that the bug no longer reproduces **and** that the feature's `Check When Done` still passes. A fix that silences the bug and breaks the feature is not a fix.
6. **Hand off a regression test** to `/selcy-test`, or write one inline. A bug fixed without one is a bug that can come back unnoticed.

It never fixes a symptom it cannot explain, never stacks changes until something works, never refactors unrelated code while in there, and never adds a feature even one the bug obviously suggests.

**One important behavior:** if the bug reveals a flawed decision rather than a coding mistake, it points at `/selcy-sdd specs <feature>` rather than papering over it. A bug caused by a wrong standards file is not fixed by editing code around it.

### `/selcy-grill` — one decision, settled

**Run before a change whose design is still open.** The interview primitive behind `/selcy-sdd`, on its own, on one decision in a running project.

You run it instead of guessing. You have a change in mind, you can feel the design is not settled, and you know that if you start building now the builder will either invent the answer or stop and ask mid build. This settles it first.

**When to run it:** before a change with two or three plausible shapes; when `/selcy-implement`'s gate failed on an owed decision; when you disagree with a standards file; when `/selcy-debug` said the decision was wrong, not the code.

Do not run it for a change with one obvious implementation. Grilling a settled question wastes everyone's time and trains you to skip the skill when the question is hard.

**How it works:**

The decision is a **tree**, not a list. It works the tree in **rounds**, and each round asks the whole **frontier**: every question whose prerequisites are already settled. A question that depends on another question still open belongs to a later round. Each round of answers reshapes the tree, so the interview never asks something it is about to invalidate.

Every question is a decision panel with 2–4 concrete options, each with a one line consequence, and exactly one marked `(recommended)` with a one line why. Worded so "yes" accepts the recommendation.

**Finding facts is its job, never yours.** When a frontier question needs a fact, it reads the code, the config, or the bundle. "Which fields does the Invoice have" is answered by `schema.prisma`, and the schema is more likely to be right than your memory of it.

It ends with one confirmation round — the whole decision shown back, every resolved branch with its source — and only then writes anything.

**Where the decision goes:**

- A `context/` bundle exists → the standards file that owns it, as a surgical edit. Then `/selcy-sync`, because a standards change may have made specs stale.
- No bundle → `decisions/` at the project root, one dated file per decision. If `/selcy-audit` runs later, that directory is the first place it looks.
- Load bearing and hard to reverse → also an ADR, but only when it is all three: hard to reverse, surprising without context, and the result of a real trade off. Otherwise the line in the standards file is enough and an ADR is ceremony.

It never builds anything, never asks a question it could answer by reading, and never skips the confirmation round.

### `/selcy-debt` — what outlives this chat

**Run when you find a bug that is not yours, or learn a gotcha the next chat needs.** Records both in `context/debt.md`, so the current chat stays clean and the finding has a home.

Two things pile up in a running project and have nowhere to go:

1. **A pre-existing bug found while building feature N that belongs to feature M.** Not a regression from your feature, and not yours to fix inside this feature's scope. Without this skill, one of three things happens: you fix it now and blow through the feature's scope, you write it in chat and the next chat never sees it, or it lands in `progress-tracker.md` Session Notes where it sits unowned until someone re-trips it.
2. **A gotcha.** The seed script only works with the flags in one order. The E2E suite has to start before the dev server. The Dockerfile copies `prisma` before it can generate the client, so a schema change needs a clean build. Hard won, expensive to relearn, and currently accumulating without bound.

**Commands:**

```bash
/selcy-debt              # record mode: you bring the finding, it writes it down
/selcy-debt list         # read only: grouped by owner, open first, resolved last
/selcy-debt auth         # read only, filtered to one module — run before you touch it
/selcy-debt resolve 4    # mark one finding resolved, with the how and the commit
/selcy-debt triage       # assign an owner to every unowned finding, one panel
```

**The one rule that makes it work: the bug gets an owner, and the owner is a feature, not a person.** The owner is the feature whose scope the fix falls inside — never the feature that found it, which goes in a separate `found-while` field. Cross cutting findings are `foundation`. Findings with no clear owner are `unowned`, which means *triage me*. Those three are the only options.

That distinction is the whole value: feature 07 finds the bug, feature 03 owns it, and feature 07's chat does not have to fix it to close.

**Every row requires evidence.** "The select component is broken" is not a finding. "Every `Select.Value` renders `undefined` because the shared wrapper does not forward the slot prop, reproduced on `/customers` and `/settings`" is a finding. If you cannot state how you know, you have not found it yet.

After recording, it answers one question out loud: **does the current feature still ship?** Yes, the finding is outside its scope → finish the feature and name the exact next step for it, a new chat running `/selcy-debug` or `/selcy-implement` scoped to the owner. No, it blocks → say so and stop, rather than fixing another feature from inside this chat. Unsure → ask.

Rows are never deleted or renumbered; resolving edits `status` in place, and the resolved rows are the audit trail.

It never fixes the finding it records — recording is its entire job, and a skill that both records and fixes ends up fixing from inside the wrong feature's chat. It never writes to `progress-tracker.md` Session Notes; that is where the unbounded growth came from.

### `/selcy-sync` — the honesty check

**Run after you edit a `context/` file by hand, or after a feature lands.**

The bundle is a set of contracts. A standards file is a contract every feature spec inherits. When you edit one by hand, every spec that depends on it is now potentially stale, and the next `/selcy-implement` chat will read a spec whose details no longer match the standards it is supposed to follow. This skill is what catches that.

**Commands:**

```bash
/selcy-sync              # reconcile everything, in order
/selcy-sync stale        # only the drift check; fast, see what a manual edit broke
/selcy-sync progress     # only the progress-tracker reconciliation
```

**What it does, in order:**

1. **Reconcile `progress-tracker.md`** against the repo. For each feature: Completed → verify the evidence exists (code, tests, commit). In Progress → verify the work is partway. Next Up → verify nothing in the repo already built it. It corrects a cell, never rewrites the file, and flags unexpected state instead of clobbering it.
2. **Drift check** — the reason this skill exists. For each standards file, it compares it against every feature spec that references it:

   | Standards file | What it checks |
   | --- | --- |
   | `architecture-standards.md` | Does any spec place its feature in a module this file no longer names, or cross a boundary it no longer allows? |
   | `security-standards.md` | Does any spec describe an auth, authorization, or validation approach this file contradicts? |
   | `error-handling.md` | Does any spec define an error shape or category this file no longer defines? |
   | `testing-standards.md` | Does any spec promise tests this file no longer requires? |
   | `data-model.md` | Does any spec reference an entity, column, or index this file changed or removed? |
   | `architecture-context.md` | Does any spec name a stack entry, invariant, or env var this file no longer has? |

   For each drift found, it reports the file and line that changed, the spec and section that now contradicts it, and the exact `/selcy-sdd specs <feature>` command to fix it.

3. **Flag what it must not touch**: curated prose you wrote by hand, a spec whose feature is In Progress (syncing mid build would change the contract under the builder), and the feature list itself.

**It never rewrites a feature spec, even one it found stale.** It detects and reports. Regenerating is `/selcy-sdd`'s job, because regeneration may surface a new owed decision that needs a round.

**The full flow after editing a standards file:**

```bash
# 1. You edit error-handling.md by hand (say, adding a RATE_LIMITED category)

/selcy-sync              # 2. detect: which specs did that make stale?

/selcy-sdd specs 04-debt-entry   # 3. regenerate each stale spec
                                  #    (sync tells you the exact commands)
```

Skip step 2 only when you already know which features your edit touches. Run it when you do not. Editing `error-handling.md` touches every feature, since every server action uses the contract, so that is a case where sync is the safety net that matters.

### `/selcy-orchestrator` — the universal end-to-end loop

**Run on any AI coding agent — from a rough idea or an approved `context/` bundle through design, delegated parallel implementation, distinct-model review, milestone PR, and optional deploy.**

`scripts/orch-state.py detect` automatically detects your host (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes), installed runners, design tools, and current project stage. Human-gated stages (optional `/selcy-brainstorm`, `/selcy-sdd`, UI prototype approval, milestone PR merge, optional `/selcy-deploy`) run interactively with you; code-writing and code-reviewing stages are delegated to isolated workers (`../wt-<NN>` worktrees via native subagents, Orca workers, or `scripts/runner.py`) enforced by zero-token gates.

**Prerequisites.** All four must hold before the first code delegation:

1. A `context/` bundle exists (or the orchestrator guides `/selcy-brainstorm` → `/selcy-sdd` interactively with you first) and passes `scripts/verify-gate.py --mode bootstrap`.
2. `context/progress-tracker.md` names a valid `Current Goal` in `context/feature-specs/` and records `## Models` (`build:`, `review:` ≠ `build:`, `test:`). For UI projects, `context/ui-context.md` records `design cadence: upfront-all` (generate & approve all UI prototypes before any coding) or `per-feature`.
3. A verified delegation path is available: native host subagents, Orca workers, or a supported CLI runner on `PATH` (`opencode`, `claude`, `agy`, `codex`, `gemini` via `scripts/runner.py`).
4. State is initialized in `context/.orchestrator-state.json` via `scripts/orch-state.py init` (plus optional Hermes Kanban cards only when running inside Hermes with `kanban` enabled).

After every merged feature or wave, the orchestrator emits a **Progressive Validation Packet** automatically — live preview URL verified with `scripts/orch-state.py probe-preview`, local dev login credentials, 2–4 plain-language *"what to look for and try"* steps, and (for UI features) `check-design-artifact.py --verify-live-css` token parity plus side-by-side Prototype vs Live screenshots.

**The fourteen skills, and what the orchestrator does with each.** Every skill sits on one side of a clean boundary: human-gated stages run interactively directly with you (never answered on your behalf), while implementation, debugging, checking, testing, debt recording, and syncing delegate to isolated fresh contexts. `/selcy-orchestrator-ops` stays outside the loop as the human-invoked on-call recovery layer.

| Skill | Relationship | Why |
| --- | --- | --- |
| `/selcy-brainstorm` | **Interactive direct (Stage 0, optional).** | Helps shape a vague idea into `docs/prd.md` with your answers before SDD starts. |
| `/selcy-sdd` | **Interactive direct (Stage 1).** | Interviews you verbatim to lock standards, `design cadence: upfront-all \| per-feature`, and feature specs. |
| `/selcy-audit` | **Interactive direct (brownfield > 5 features).** | Reverse-engineers `context/` from real code on unfamiliar multi-milestone repos. |
| `/selcy-sdd change` | **Interactive direct (scoped brownfield `<= 5` CRs).** | Interviews a deliberate change, computes blast radius, and writes one change spec worked like any feature. |
| `/selcy-design` | **Delegates (or runs in host MCP) + mechanical approval gate.** | Runs `/selcy-design full` before ANY coding when `design cadence: upfront-all`, or per UI feature when `per-feature`. Implementation stays blocked until `check-design-artifact.py` passes and you approve (`orch-state.py approve-design`). |
| `/selcy-implement` | **Delegates to isolated worker (`../wt-<NN>`).** | Pointer-only invocation running the input-coverage gate, building, checking `## Check When Done`, updating tracker, and committing. |
| `/selcy-check` | **Delegates to fresh distinct-model worker (`review:` ≠ `build:`).** | Runs consolidated 4-lens + standing DoD review (`review milestone <slug>`), live browser `verify`, `--verify-live-css` parity, and `security-scan.py`. |
| `/selcy-test` | **Delegates (risk-triggered in milestone mode).** | Fresh session on `<test-model>` when builder tests miss critical invariants, Tests lens flags gaps, or brownfield code changed. |
| `/selcy-debug` | **Delegates on contract-defined bugs (max 2 rounds).** | Resumes the same build session when code disagrees with a written contract; blocks immediately on owed decisions. |
| `/selcy-grill` | **Interactive direct / named on owed decisions.** | Settling an open decision belongs strictly to the engineer. |
| `/selcy-debt` | **Delegates (`record` only).** | Logs out-of-scope bugs/gotchas in `context/debt.md` without modifying app code. |
| `/selcy-sync` | **Delegates after each wave lands.** | Reconciles `progress-tracker.md` and detects standards-to-spec drift; names `/selcy-sdd specs` if stale specs appear. |
| `/selcy-deploy` | **Interactive direct (Stage 6, optional).** | Offered explicitly after you merge the milestone PR into `main`; never deploys unattended. |

Same source as the skill: **[the routing section of `selcy-orchestrator`](skills/orchestrator/selcy-orchestrator/SKILL.md)** — if the skill and this README ever disagree, the skill is the contract.

**The loop it runs:**

1. **Read `progress-tracker.md`.** Current Phase, Current Goal, Completed, In Progress. The file is the only source of truth; the orchestrator forgets between turns.
2. **Delegate one feature.** One feature per card, chained in order so a failure stays contained. The delegation runs `/selcy-implement <NN>` — the real builder skill, not a prompt the worker wrote, because the builder's input coverage gate is what makes an unattended build safe. The first delegation creates a build session named `feat-<NN>-<slug>` and **records the session id in the card**.
3. **Wait.** Never background it, never time it out and move on. The wait is allowed to block the turn — a build that finishes with nobody watching its exit code is how completed work goes unnoticed.
4. **Review**, in a new session on a **different model than the one that built it**. In **milestone mode** (recommended default), intermediate features merge via fast 0-token mechanical gates (`milestone-git.py merge-feature --defer-review`) and one consolidated 4-lens + standing DoD review (`<prefix>-milestone-<slug>-review`, `@selcy-check review milestone <slug>`) runs once across the full milestone diff before `milestone-git.py finish`; in trunk/single-feature mode, per-feature `<prefix>-<NN>-<slug>-review` runs per slice. The reviewer reads the spec and code on disk and reports findings only — it never edits code. **Which model is your call** — it asks once, records the answer in `## Models`, and reuses it.
5. **Test**, in a new session `feat-<NN>-<slug>-test`, on the model you named for test. The tester writes the suite from scratch from the spec, not from the builder's reasoning, and runs it.
6. **Verify.** Green output is a claim, not proof. It checks the spec's `## Check When Done`, the reviewer's findings, the test result, and re-reads the tracker to confirm the builder itself moved the feature to Completed.
7. **Advance.** If it all passed, loop to step 1 for the next feature.
8. **Stop.** If it failed, or the builder asked a question the bundle does not answer, it stops and reports. Never retries blindly, never answers an owed decision, never edits the spec to make a failure go away. It tells you in its reply, not only in the card — a blocked card is a request for a decision, and you are not watching the board.

**The session contract, which is what keeps the run auditable:**

| Work | Session | Resumed? |
| --- | --- | --- |
| Build | `feat-<NN>-<slug>` | Yes — an interrupted build resumes this session |
| Review | `feat-<NN>-<slug>-review` | No, always new |
| Test | `feat-<NN>-<slug>-test` | No, always new |
| Verify | `feat-<NN>-<slug>-verify` | No, always new — only when the desk check leaves a `Check When Done` item unproven |

Without this, one feature ends up as `feat-04`, `feat-04-r1`, `feat-04-r2` running side by side and you cannot tell which is real. The session id in the card is what makes a resume possible at all, which is why the worker writes it **before** the run finishes, not after — a worker that dies mid-build has to leave a session behind that the next tick can find.

The worker never deletes sessions. If the list has probe sessions, it names them in the card and leaves them for you to remove.

**The worker has no memory between ticks.** Every dispatcher tick is a fresh turn, and a gateway restart or a reclaimed card does not carry the previous turn's chat forward. Anything held only in chat is forgotten by the next tick — which is why it can look like the worker ignored an instruction you already gave it. It writes everything the next tick needs somewhere durable: the build session id, the review and test model choices, the block reason, and feature progress all live in the card or in `context/`, never in chat. If a rule you gave it in a previous tick is not in the skill, the card, or a `context/` file, it does not have it — and it says so rather than silently proceeding without it.

**The four stop conditions:**

| Kind | What happened | What it surfaces |
| --- | --- | --- |
| **Failed** | The build errored | The error and the spec section it was working on |
| **Owed decision** | The builder asked a question the bundle does not answer | The question verbatim. It never answers it, never picks the recommended option on your behalf |
| **Gate mismatch** | The builder claimed done but a `Check When Done` item is unaddressed, or the tracker did not advance | Which item |
| **Review or test failure** | The reviewer found a blocking issue, or a test is red | The finding verbatim, and which session produced it |

A single feature failure stops the loop, because the next feature may be built on a broken foundation.

**What it never does:** never writes application code, never edits a file under `context/`, never answers an owed decision, never batches features, never marks a feature complete, never creates a second build session for a feature that already has one, never runs the other skills itself, never gives a time estimate for a build (it reports state instead, which is verifiable and does not expire), and never waits on you for a push credential you already approved.

Full setup walkthrough: **[docs/orchestrator-runbook.md](docs/orchestrator-runbook.md)**.

---

## A full feature cycle

One feature, one chat, start to close:

```bash
# New chat. Build one feature.
/selcy-implement 03

# It builds, runs Check When Done, updates progress-tracker.md, commits.

# Write the suite for what just changed.
/selcy-test

# Prove it against the spec, on the real app.
/selcy-check verify

# Close the chat. Open a new one. Next feature.
/selcy-implement 04
```

Something breaks at any point:

```bash
/selcy-debug
```

You edit a context file by hand:

```bash
/selcy-sync
```

You want the whole build unattended after approving the plan:

```bash
/selcy-orchestrator
```

## An existing project

The loop above assumes you started it. Most projects are not started by you.

```bash
# The code already exists. No context/ bundle. Read it, write the bundle from it.
/selcy-audit

# It reports gaps (fields the repo cannot answer) and findings (problems in the code).
# Record the findings before they get lost.
/selcy-debt

# Now the rest of the loop works unchanged.
/selcy-implement 03
```

Not sure the bundle still matches the code after months of manual edits:

```bash
/selcy-audit verify      # read only: reports stale, missing, and wrong
```

About to touch something whose design is still open, and the bundle does not settle it:

```bash
/selcy-grill             # settles it, writes it to the standards file
```

You want to change the project deliberately — content, UI, an endpoint, the database, core internals — and you want to know what else it will break before you touch it:

```bash
/selcy-sdd change        # interviews the change, computes the blast radius, writes one change spec

# It reports: which specs and standards files this change makes stale,
# which surfaces have no test coverage (get /selcy-test on those FIRST),
# and the exact next step.

/selcy-implement 08      # a new chat, builds the change spec like any feature
```

## Why this exists

The `/scope` and `/architect` style of skill is deliberately one decision at a time. That is correct for a living project, but expensive at project start, when you want the whole context bundle written once and then forgotten about. `/selcy-sdd` front loads the interview, then batch writes.

It also closes the gaps where a builder most often hallucinates: security rules, architecture shape, the error contract, the testing contract, the data model, money and timezone handling, and the environment variable list. Each is decided once, written to a standards file, and inherited by every feature spec.

The fourteen skills exist because each is a distinct job with a distinct contract, and mixing them is what causes the failures they prevent: a builder that reviews its own code shares its own blind spots (`selcy-check`), a test suite that proves the tests but not the spec (`selcy-check verify`), a fix that silences a symptom without explaining it (`selcy-debug`), a standards edit that silently invalidates specs nobody regenerates (`selcy-sync`), a decision settled in chat and lost by the next one (`selcy-grill`), a finding that outlives the chat that found it and gets re-tripped (`selcy-debt`), a project that already exists and cannot get through the greenfield door (`selcy-audit`), a deliberate change with no blast radius that breaks a surface nobody checked (`selcy-sdd change`), a human bottleneck the loop does not actually need (`selcy-orchestrator`), an idea that is still a feeling being frozen into a feature list it cannot support (`selcy-brainstorm`), and a stalled board no one is watching (`selcy-orchestrator-ops`).

## Requirements

Any Agent Skills client: Claude Code, OpenCode, Codex, Cursor, GitHub Copilot, Gemini CLI, Windsurf, and [75 more](https://agentskills.io/clients). No runtime, no service, no tokens. `git` is the only required CLI — used by `/selcy-test`, `/selcy-check review`, and `/selcy-sync`. `/selcy-deploy` has its own preflight CLI requirements, named in its own skill.

`/selcy-design` works both with Open Design MCP and without it. When no Open Design MCP server is running, installing **[Impeccable](https://github.com/pbakaus/impeccable)** (`npx impeccable install`, Apache-2.0, zero account) enables the recommended `impeccable-prototype` backend and 63-rule `impeccable detect` integration inside `check-design-artifact.py`. Teams without either tool can still opt into `static-html-fallback` with SELCy's built-in mechanical quality bar (legacy `antislop*` + `ui-ux-pro-max` companion profiles remain supported as well).

`/selcy-orchestrator` works across **all AI coding agents** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, and Hermes) using Python 3, `git`, and universal JSON state (`context/.orchestrator-state.json` via `scripts/orch-state.py`), with Hermes Kanban supported as an optional background autopilot adapter. See **[docs/orchestrator-runbook.md](docs/orchestrator-runbook.md)**.

## Verifying this repo

Five read-only scripts in `tools/` verify the skills and their helper scripts (a sixth, `benchmark_collect.py`, gathers metrics for the A/B protocol in [docs/benchmark-round3.md](docs/benchmark-round3.md)), and nothing in `skills/` ships them — they are repo tooling, not part of the bundle an agent installs.

```bash
python tools/validate_skills.py   # all 14 SKILL.md files against the official skills_ref validator
python tools/check_refs.py        # every /selcy-* and @selcy-* reference resolves to a skill that exists
python tools/lint_skills.py       # YAML safety, <500-line budget, references/ links & anchors, anti-drift & portability checks
python tools/eval_triggers.py     # deterministic TF-IDF trigger routing & pairwise description collision check
python tools/test_scripts.py      # unit tests for runner.py, verify-gate.py, milestone-git.py, and benchmark_collect.py
```

Run all five before committing any change to a skill, helper script, or `README.md` — strict YAML errors, broken `references/` links, hardcoded machine paths, stale backend names, mixed-language prose, over-budget `SKILL.md` files, description routing regressions, or script regressions all exit non-zero.

All five run on every push and pull request that touches `skills/`, `tools/`, `docs/`, or `README.md` — [.github/workflows/validate-skills.yml](.github/workflows/validate-skills.yml).

## License

MIT
