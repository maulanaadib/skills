---
name: selcy-sdd
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent, AskUserQuestion
description: "Interviews the engineer across product, architecture, security, error handling, testing, data model, and deployment in structured frontier rounds, then generates the full context/ SDD bundle plus numbered feature specs (or one blast-radius change spec in change mode). Use when starting a greenfield project (/selcy-sdd or /selcy-sdd lite), resuming an interrupted bootstrap, regenerating context/ or specs, or planning a deliberate multi-surface change (/selcy-sdd change)."
---

## What this skill does

The one-shot SDD generator. It does the slow, careful part once: it interviews you across every dimension `/scope` and `/architect` would cover, in batched decision panels, until nothing load bearing is left open. Then it writes the whole spec driven development context bundle in one pass, in the exact shape your project already uses, plus one numbered feature spec per feature.

After it runs, you never need it again for this project. You build each feature in its own new chat with `/selcy-implement`, pointing at one feature spec file. No chat memory is needed at any point: all state lives in files.

It exists because `/scope` and `/architect` are deliberately one decision at a time. That is correct for a living project, but expensive at project start, when you want the whole context bundle written once and then forgotten about. This skill front loads the interview, then batch writes.

It is the greenfield door. On a codebase that already exists, the door is `/selcy-audit`, which reads the code and writes the same bundle from it. On a decision that is still open later in the project, the interview is available on its own as `/selcy-grill`. On a deliberate change to a project that already has a bundle, the door is `change` mode, below.

## When NOT to run `/selcy-sdd`

- **One-file fix, typo, or throwaway spike:** edit directly — do not seed a `context/` bundle for disposable work.
- **Urgent bug or production hotfix:** run `/selcy-debug` directly.
- **Single open architectural/product question:** run `/selcy-grill`.
- **Small greenfield script or 2–3 feature MVP:** prefer `/selcy-sdd lite` (engineer chooses; never auto-inferred).
- **Existing codebase with no `context/` bundle:** run `/selcy-audit` first instead of interviewing over real code.

## The design question the interview must ask

A product with a user-facing surface has a **build order and prototyping backend** question that only the engineer can settle: does the project prototype its screens upfront before coding, and which prototyping backend should render them?

Ask it once, at the stage that covers the product's surfaces, as a panel:

- **Design first, upfront-all (`/selcy-design full`, recommended default when the product has more than one or two distinct screens, or when the engineer wants mockups to review before code is written).** Every feature spec that renders a screen carries a `## Design Reference` section (`None.` for no-UI features), the engineer chooses the prototyping backend explicitly (`open-design` / `open-design-windows` when Open Design MCP is active, `impeccable-prototype` for fast local HTML+CSS + 63-rule WCAG AA check, or `static-html-fallback` for zero-dependency local HTML — always presenting all alternatives whether Open Design MCP is detected or absent), and `/selcy-design full` generates all UI prototypes upfront in one warm session for a single human approval before implementation begins (`per-feature` cadence remains available if the engineer explicitly wants prototypes drawn just before each feature).
- **Build directly (recommended when the product is API-only, or has a single utility screen the spec already pins down completely).** Specs carry no `## Design Reference`; `/selcy-design` is never invoked.

Record the answer in state. It decides whether feature specs carry a `## Design Reference` (see the minimum spec density floor below), not whether the loop works — both modes are first class. Never answer this for the engineer; a design-first loop imposed silently is extra work per feature the engineer never asked for, and a build-direct loop imposed on a visual product is how "great design, mismatched implementation" happens.

## The loop it hands off to

This is the workflow the generated files are shaped for. Read it as the contract the output must serve:

1. New chat. Run `/selcy-implement <feature>` (or just ask: read `context/feature-specs/NN-name.md` and build it).
2. The builder reads `AGENTS.md` at the project root, which sends it to the context files in order, then the one feature spec.
3. **When UI features carry a non-empty `## Design Reference`, `/selcy-design full` runs once upfront before implementation (recommended default `design cadence: upfront-all`), or `/selcy-design NN` runs before that feature under `per-feature` cadence.** It exports `design/NN-<slug>-ref.html` + PNG screenshots and writes `design/NN-*.md` using the chosen backend (`open-design`, `impeccable-prototype`, or `static-html-fallback`). After the engineer approves, each builder reads both the spec and the approved design note.
4. It builds. Nothing else in the bundle is in scope for that chat.
5. It updates `context/progress-tracker.md` (completed, in progress, next up, open questions, session notes).
6. You close the chat. Open a new one. Next feature spec. Same pattern.

Two rules make that loop safe across chats:
- **One feature spec per chat.** Never two. That is what keeps a mistake in one chat from touching the others, and what makes each chat cheap to throw away and redo.
- **Progress lives in `progress-tracker.md`, never in chat memory.** If it is not written to that file, the next chat does not know it happened.

## Artifact ownership

Writes only these, all under `context/`:

**Product and state**
- `AGENTS.md` at the **project root** (the read order, the entry point every later chat reads first). Root, not `context/`, because that is where agents auto-load it from — a read order that is not auto-loaded is a read order the builder has to be told about, and the orchestrator's builder is a bare `opencode run` that loads nothing else.
- `context/product-context.md` (the why: problem, users, success metrics, non goals)
- `context/project-overview.md` (the what: product definition, goals, features, scope)
- `context/progress-tracker.md` (current phase, completed work, open questions, next steps)

**Technical standards** (one concern each, so no feature spec rederives them)
- `context/architecture-context.md` (stack, system boundaries, storage model, invariants, SLOs, and production readiness targets from [references/production-readiness.md](references/production-readiness.md))
- `context/architecture-standards.md` (architecture style, module boundaries, when to split)
- `context/security-standards.md` (auth, authorization, validation, secrets, compliance)
- `context/error-handling.md` (error contract, logging, observability)
- `context/testing-standards.md` (test pyramid, what is tested first, definition of done)
- `context/data-model.md` (canonical entities, indexes, migration rules)

**Presentation and process**
- `context/ui-context.md` (theme, colors, typography, component conventions)
- `context/code-standards.md` (implementation rules and conventions)
- `context/ai-workflow-rules.md` (development workflow, scoping rules, delivery approach)

**Feature specs**
- `context/feature-specs/00-project-setup.md` (scaffold plus boilerplate cleanup, always first; plus the GitHub repo and the first deploy when Stage 5b and 5c asked for them)
- `context/feature-specs/NN-kebab-name.md`, one per feature
- `context/.sdd-state.md` (the resume state, see below; dot prefixed so it is clearly internal)

It does not write `docs/specs/` (that is `/architect`'s), does not write `docs/scope/` (that is `/scope`'s), and does not write application code. If a `docs/` SDD pipeline already exists in this project, ask before writing the `context/` bundle: the two conventions should not both be seeded.

Never overwrite an existing `context/` file without asking. If the bundle already exists, route to resume mode, which gap fills and regenerates only what you ask for.

**The root `AGENTS.md` is the one file this skill writes outside `context/`, and it needs two guards.**

- **Never overwrite one a human wrote.** Before writing it, check whether it already exists. If it does and it does not carry the marker below, stop and ask: quote the existing content into the bundle and credit it, or ask permission to replace it. An `AGENTS.md` another tool or engineer authored is their file, and this skill silently replacing it is exactly the failure mode `/selcy-audit` guards against.
- **Mark what you generate.** Every `AGENTS.md` this skill writes starts with a comment marking it generated: `<!-- generated by /selcy-sdd; regenerate with /selcy-sdd context -->`. That marker is how a later run tells its own output from a curated file, and it is the only reason the guard above can be cheap instead of always asking.

**Migrating a project that has `context/AGENTS.md`.** Move its contents to the root `AGENTS.md` and delete the `context/` copy, so the two never diverge. Ask before deleting the old file; do not remove it silently. A project with no root `AGENTS.md` and a `context/AGENTS.md` is a project from before this rule, and the move is a one-time step.

## Resume state: `context/.sdd-state.md`

Every answer, every decomposed feature, and every per feature decision lives in `context/.sdd-state.md`. This is what makes new chat resumption possible: the skill is stateless between chats, the file is the memory.

- Written after every interview round, not only at the end. If a chat dies mid interview, the next `/selcy-sdd` picks up at the last answered round.
- Format and field meanings are in `state-format.md`. Read that file before reading or writing state.
- It is internal: dot prefixed, and `AGENTS.md` never points later chats at it. Builders read the generated context files, not the state.

## Asks vs acts

Same discipline as `/scope` and `/architect`, compressed into one pass:

- **INFER**: anything the prompt, the repo, or already answered state reveals. Never re ask it.
- **LOOK UP**: anything you can find in the environment (the repo, the filesystem, what is installed). Never ask the engineer for a fact you could look up yourself.
- **ASK**: only what the engineer alone knows (business rules, preferences, constraints, taste). Batched, up to 4 per round, as many rounds as it takes.
- **RECOMMEND**: anything expertise settles. Every round is an options panel with exactly one `(recommended)` and a one line why. You may override any pick. Never a neutral menu, never a silent decision.

The interview is complete when every dimension in `interview-guide.md` is answered, inferred with the inference stated back to you, or marked not applicable with a reason. A short interview is a red flag here, same as `/architect`: a real project spans many dimensions.

## Commands

One command, intent inferred from state (never a subcommand you must memorize):

- **No state yet** → full interview, then generate everything. The default first run.
- **State exists, no argument** → resume. Re reads state, tells you where you stopped, continues from there.
- **`resume`** → same as above, explicit. Use this in a new chat.
- **`specs`** → skip the interview, regenerate every feature spec from current state and context. Use it after you edit state or a context file by hand and want the specs to match.
- **`specs <feature>`** → regenerate or add one feature spec only. Use it to enroll a feature you forgot, or to rework one spec without touching the rest.
- **`context`** → regenerate only the six context files plus the root `AGENTS.md` from state. Use it when the interview answers changed but the feature list did not.
- **`change`** → the modification door. Interview the change, compute its blast radius, write one change spec. Works on any bundle, including one written by `/selcy-audit`. See **Change mode** below.
- **`lite`** → the small-project door. Same design tree, pre-cut frontier: a landing page, a portfolio, a personal tool under ~3 features. Stages 2 and 3b–3e default instead of asking, shown once as a standards panel for approval (you can edit any default there). Same 15-file bundle, same downstream contracts — the interview is shorter, the output is not. The lite interview is specified in `interview-guide.md` under **Lite tier**. Detection is never automatic: this is your call to make, never the skill's or the orchestrator's recommendation.

Ambiguous (a feature name that also looks like a keyword) → infer the most likely reading, say which one you chose.

## Portability (any OS, any agent)

Any Agent Skills client on macOS, Linux, Windows. Shell snippets are POSIX reference, not literal scripts; use your agent's cross platform file tools (read, search/glob, write, create dir) for every file action. Create `context/feature-specs/` with your write tool, not `mkdir`. No interactive question picker → ask every panel as plain text with the same options and the same `(recommended)` marker.

Bundled files, all paths relative to this skill's folder, read on demand not upfront:
- `interview-guide.md` (the question dimensions and round mechanics) read before the first question.
- `state-format.md` read before first reading or writing state.
- `decision-gate.md` (the per feature clear versus unclear decision test) read before generating any feature spec.
- `templates/*.md` read only at write time, one per output file. `templates/change-spec.md` is read only in change mode.

## Execution

### Step 0: Route

Read `context/.sdd-state.md` if it exists (else fresh). Then:

- **`docs/prd.md` exists and no state does** → read it before the interview, and say in one line that you are reading it: answers it already settles are not re-asked — the interview confirms or corrects them rather than discovering them. The PRD is an input, never the bundle: nothing in `context/` is written from it until the interview's own confirmation panel is approved, and if the PRD contradicts what the engineer says in the interview, **the engineer's answer wins and you say so**.
- Fresh → Step 1.
- Argument is `lite` → set `Tier: lite` in state, then Step 1 under the lite interview in `interview-guide.md`. A state that already says `Tier: lite` follows it without an argument.
- State exists and argument is `resume` or empty → Step 1, resuming from the last answered round.
- Argument is `specs` → skip to Step 4, all features.
- Argument is `specs <feature>` → skip to Step 4, that feature only.
- Argument is `context` → skip to Step 3.
- Argument is `change` → **Change mode**, below.

Tell the user which route you took in one line.

### Step 1: Interview

Read `interview-guide.md` in full before asking anything, then run it. It holds the stages, the round mechanics, the **Lite tier** door, and the completeness gate. Save state after every round.

The interview ends with one confirmation panel: the full plan (stack, build approach, workflow tier, ordered feature list, deferred list) shown back for approval. Only after you approve does generation start. Until then, anything can still change.

### Step 2: Freeze the feature list

From the approved plan, fix the ordered feature list and numbering. **`00-project-setup` is always first**, written from the Stage 3 stack decision: it scaffolds the project and cleans the framework boilerplate, and no product behavior lives in it. Then `01`, `02`, ... Numbering is stable once written: a later added feature gets the next free number, existing ones never renumber (that would break every chat that references a file). Foundations next, then slices in build order, then deferred (deferred features get no spec yet, only a line in `project-overview.md`).

Write the list to state.

**Build the dependency graph before the list is frozen.** Every feature carries
a `## Depends-On` section in its spec (see the minimum spec density floor), and
those edges are the only thing the orchestrator may schedule from — it never
infers an edge. Two checks run here, both on the actual edges the interview
produced:

1. **Acyclic.** The graph must be a DAG. A cycle (`03 → 05 → 03`) is a
   planning error, and it surfaces here as a stop, not mid build when two
   features are each waiting on the other. If a cycle appears, ask which edge
   is wrong; do not silently drop one.
2. **File/module overlap.** Two features that touch the same module, the same
   migration, or the same config file are **serial regardless of what their
   specs say**, because a parallel build of both would produce conflicting
   diffs that the fan-in cannot merge cleanly. When two unconnected features
   both name module `reports/` in `## Named services and surfaces`, say so at
   this stage: either they become a dependency edge (one waits for the other),
   or the engineer confirms they genuinely own disjoint files. Detecting the
   overlap here, before the build, is cheap; discovering it at merge time is a
   conflict the engineer has to unravel by hand.

Report the graph in the confirmation panel: the waves (see
`/selcy-orchestrator` for the wave model), the longest chain (critical path),
and which features are parallel-safe. The engineer may rewrite any edge — the
edges are their scheduling decisions, the skill only enforces that they are
explicit and consistent.

**Split oversized features before the list is frozen.** A feature spec that is too large is not a feature, it is several, and the cost of discovering that mid build is a confused builder, many iterations, and a build that has to be abandoned and restarted. The signal is not line count alone; it is any of:

- **More than one module.** A feature that touches auth, invoices, and PDF rendering is three features that happen to be described together.
- **More than one distinct user-facing surface with its own state.** A page plus a background job plus a settings panel.
- **A piece that could ship and be verified on its own.** If one part of the feature has a working `## Check When Done` without the other parts, it is a separate feature.
- **Roughly more than a dozen `## Check When Done` items.** Beyond that the builder loses the thread of what it is proving.

When a feature trips any of these, split it into parts that each stand alone, and letter them instead of renumbering: `11-audit-maintenance`, `11-backup-restore`, `11-deploy-acceptance`. The parent number keeps the relationship visible and the letters keep the order. Never renumber existing features to make room — a lettered suffix is how a split avoids breaking every file that already references `NN-name`.

Say the split out loud in the report, with the reason. The engineer may disagree and want it whole; that is their call, and a split proposed at the feature list stage costs one sentence to undo, while a feature discovered to be too large mid build costs a restart.

**A spec that is too thin is the same failure, in the other direction.** A feature list of headings is not a plan, it is a prompt for the builder to decide what the spec should have said. Every decision the spec leaves open is a decision the builder makes alone, mid build, and whatever it guesses becomes the contract the next feature inherits. The minimum a feature spec carries, all of it, every feature:

- **Named data.** The entities, fields, and the migration name, or an explicit statement that this feature adds no schema. "CRUD customer" without the fields forces the builder to invent them, and invented field names leak into every downstream feature.
- **Named services and surfaces.** The module or file the work lives in, and the routes or pages it exposes. "Add a list page" without the path is a guess the builder makes once and every later feature depends on.
- **A `## Depends-On` section — explicit, never inferred.** Either a list of feature numbers this feature requires to be built first (`## Depends-On: 02, 03`) or `## Depends-On: none`. Never blank, never "see above". Dependency is a scheduling decision the engineer owns: if the feature reads a table another feature creates, or renders a screen another feature routes to, the engineer says so; a spec that leaves it silent is a spec that lets the orchestrator guess, and the orchestrator must not guess. When in doubt, write the conservative dependency (`Depends-On: 02`) — serial is always safe, a wrong parallel start is not.
- **Named permissions and boundaries.** Who can do what, and how the feature is isolated from other tenants, users, or modules. Absent this, the builder ships an open endpoint and calls it done.
- **A `## Design Reference` section when the feature has a user-facing surface *and* the project chose design-first.** A UI feature with no mockup is a feature the builder will design mid build, and whatever it invents becomes the look every later feature inherits. When the project chose mockups at planning time, every spec that renders a screen carries this section naming: the screens it needs, the breakpoints (desktop 1360, mobile 390, tablet 820 only when the spec asks), and whether a ready-made component covers part of it. `/selcy-design` reads this section and turns it into screens in the project's single Open Design project plus a linked `design/NN-<slug>-ref.html` and PNG; `/selcy-implement` reads both as the visual contract. A spec for a UI surface with no `## Design Reference` **on a design-first project** is an owed decision, not a license for the builder to freelance the design — say so at the confirmation panel rather than letting it pass silently. The build-direct case is the mirror image and just as binding: the engineer already answered this question at planning time, so a build-direct spec with no `## Design Reference` is the plan kept, not a gap to repair — and the section is omitted outright, never printed with a `None.` body (Step 4, item 5).
- **Honest placeholders.** When a part of the feature depends on a later feature, say so and show a placeholder that does not pretend to be the real thing. A zero that looks like a computed total is a lie the next feature has to unwind.
- **A `## Scope Limits` section with at least one deferred item and a one line why.** A spec that cannot name anything it is not doing has not been scoped; it is a wish.
- **A `## Check When Done` where every item is verifiable by running something**, not by reading the code. "Build passes" is verifiable. "The code is clean" is not. If an item cannot be phrased as an action with a pass or fail result, it is not a check.

This is the floor, not a target. A spec at the floor is buildable in one chat without the builder inventing a contract; a spec below it is an interview that happens during the build, which is exactly the failure the one-feature-per-chat rule exists to prevent.

### Step 3: Generate the context bundle

Read every file in `templates/` except `templates/feature-spec.md` and `templates/project-setup.md`, then write them all in one pass. Every ALL_CAPS placeholder in a template is an input you already gathered in the interview; apply each as you read.

Rules that apply to every generated file:
- Match the existing `context/` voice and density exactly. These are working documents an engineer scans, not reports. Terse tables, short bullets, no prose padding.
- Respect the language chosen in the interview for generated files. Code, file paths, command flags, and identifiers stay in English regardless.
- **A standards file is a contract, not a survey.** Write rules the project will actually enforce, in the imperative. If the interview did not settle a field, ask rather than inventing it. This is the one place the skill must not silently decide.
- `progress-tracker.md` is written fresh: current phase `Specs generated, build not started`, current goal feature 00, completed `None yet`, next up feature 00 then 01, and any open questions the interview left.
- **Every generated tracker carries a `## Context Bundle State` section.** List in it every bundle file this run actually wrote under `context/` (the 12 context files plus `feature-specs/`), one line each in the form `_`<path>` — exists — <writer>`_. Then append **three entries for files that do not exist yet**, and say so plainly: `context/debt.md` — will appear when used — `/selcy-debt`, `context/.reviews/` — will appear when used — `/selcy-check review`, and `context/debug-log.md` — will appear when used — `/selcy-debug`. Naming them at seeding is what makes `.reviews/`, `debt.md`, and `debug-log.md` part of the bundle's manifest instead of files a later skill invents and no other skill expects. Do not list a file that was not written, and do not omit one that was.

### Step 4: Generate feature specs

Read `decision-gate.md` in full, then process features in order, `00-project-setup` first. For each:

1. Enumerate the decisions that feature requires (data model, integrations, UI composition, behavior, edge and error handling, security), using `decision-gate.md`.
2. Resolve each against state and the generated context files. Already answered → fill it in, silently.
3. Unresolved → collect them and ask, batched, one round for that feature. This is the only place generation pauses. If a feature resolves fully, write it without asking and say so.
4. **Enforce compact bundle & atomic issue sizing before writing.** Context bloat slows every downstream build and triggers context compaction in later features:
   - **Compact contract budget:** write `context/*.md` standards as crisp tables and dense bullets — target `<= 120` lines per standards file (`<= 45 KB` total across non-spec `context/` files) and `<= 180` lines per feature/issue spec. Never pad contracts with narrative essays or duplicate rules across multiple files.
   - **Atomic parallelizable issue split:** if a feature spans `> 8` `## Check When Done` items or `> 2` disjoint surfaces (e.g., reporting API, background job, and Web UI), split it into lettered atomic issue specs (`04a-summary-csv.md`, `04b-overdue-reminders.md`, `04c-web-ui.md`) — each naming its exact `## Context Needed`, disjoint `## Touches` paths, and `## Depends-On` IDs so `selcy-orchestrator`'s `wave-plan.py` can dispatch them concurrently across parallel workers/subagents without merge conflicts.
   A split now is cheaper than a compaction spiral after the build starts.
5. Read `templates/feature-spec.md` (or `templates/project-setup.md` for feature 00), write `context/feature-specs/NN-kebab-name.md`. **The `## Design Reference` section is conditional on the planning-time design decision, and the template prints it unconditionally — so you must not.** When state records **build-direct**, omit the section entirely, heading and block: a spec for a build-direct project never carries `## Design Reference`, and `None.` in the body is not the same as omitting it. Every reader downstream tests for the section's *presence* — `/selcy-design` Step 0 stops when it cannot find it, `/selcy-check` review compares the render against it, the orchestrator schedules design-before-builder when it sees it — and a heading with `None.` underneath still passes all of those tests, so a build-direct project silently acquires a design stage nobody chose. When state records **design-first**, every spec that renders a screen carries the section with a real reference; `None.` is only ever written by a design-first project for a feature that genuinely has no UI surface. If you are about to write the heading on a build-direct project, delete the section instead — the engineer declined to design, they did not decline to design this one feature.
6. **Every spec ends with a mandatory `## Progress Tracker` section** naming the exact `progress-tracker.md` fields to update when the feature lands. This is what makes the per chat loop work without the engineer repeating instructions.
7. **Every spec except `00-project-setup` carries a `## Commit and Push` section** with the fixed order: `Check When Done` passes, tests green, lint and typecheck green, then commit and push. The branch comes from the Stage 5b branch strategy, **written, not asked**: trunk-based on `main` → the spec says commit to `main`; feature branches → the spec names the branch. The panel is only generated when the bundle names no branch strategy at all. This is what lets the orchestrator delegate the build to `/selcy-implement` without it blocking every feature on a question Stage 5b already answered. Never commit on a red test. `00-project-setup` carries the same section, minus the push step when Stage 5b recorded no repository URL: the project is local only, so it commits locally, tags `feat-00`, and never pushes — local-only is a first-class mode here, not a gap. When the project is local-only, every spec's `## Commit and Push` says `local-only` explicitly, so the builder never has to guess whether a push is owed.
8. Update state: that feature's spec is `generated`.
9. **Check every `## Check When Done` item against the standards files, now.** A check item is a claim that something will be run later, and a claim that contradicts a standards file at generation time is a red test the project has already scheduled. For each item, name the standards file that governs it — money → `data-model.md`'s money rule, errors → `error-handling.md`'s envelope, validation → `security-standards.md`'s boundary rule, tests → `testing-standards.md`'s pyramid — and confirm the item asks for what that file actually requires: the type and threshold the money rule names, the shape the envelope defines, the boundary validation happens at, the layer the pyramid tests first. An item that asks for less than the standard is a spec that ships below its own contract; an item that asks for something the standard does not name is a claim with no owner, and the item itself must say whose decision it is. This check runs at generation, not at build and not at a red test three features later — the whole point of writing the check down is that the standards are in front of you at this moment, and a currency symbol that violates the money rule is free to fix here and expensive to fix once a builder has coded against the item. When an item and a standard genuinely disagree and the standard is what is wrong, that is an owed decision for the panel, not a silent edit to either file.

Never batch questions across features. One feature's unresolved decisions per round, so you can approve or correct one feature at a time, exactly like the chat loop it feeds.

**Post-generation placeholder gate — mechanical, not taste.** The templates
carry ALL_CAPS placeholders (`<ERROR_CATEGORIES_TABLE_ROWS>` and their kin)
precisely so that a field nobody settled cannot quietly become prose: a
placeholder is a question the interview owns, and prose written over one is
the question answered by nobody. After the bundle and the specs are written,
grep the files you **wrote** under `context/` — not `templates/`, whose
markers are the scaffolding the generator consumes — for what should now be
gone:

- `<[A-Z][A-Z_]*>` in any generated context file or spec. A placeholder that
  survived generation is a field the interview did not settle and the
  generator papered over instead of asking. This is exactly the class
  `error-handling.md`'s shape was written to end: a bundle cannot spend
  forty lines defining an error envelope and leave its categories table a
  placeholder in the same file.
- `TODO`, `FIXME`, `XXX`, `TBD` in a generated file. A generated file that
  leans on a TODO is a bundle file no later chat will read as a contract.
- `etc.`, `and so on`, `as needed`, `various` in a standards file. A rule
  that cannot name what it applies to is a suggestion, and standards files
  are not suggestions (the rule above).
- A numbered invariant or rule left unnumbered. An invariant with no number
  cannot be cited by a spec, a money gate, or a review.

**A survivor is a gap, not a silently better file.** Fix it, max 2 rounds —
and a round is "fill this field from the interview, or ask the question it
implies", never "delete the placeholder to make the grep clean", because a
deleted placeholder is a contract field that vanished. Whatever survives
2 rounds is an **owed decision**: name it in the handoff report (Step 5) as
an unfilled placeholder, so the engineer knows exactly which contract the
bundle did not settle. Generation is never blocked by this gate — the bundle
is handed over with its gaps named, not hidden, and the build starts on a
bundle whose every file is either a contract or a named gap.

### Step 5: Seed commit and handoff report

**Seed commit before `00-project-setup` (anti-wipe baseline).** Whenever git is available (and the engineer has not explicitly chosen degraded `--no-git` mode), ensure a git repository exists (`git init -b main` if none yet) and create an initial seed commit containing `AGENTS.md`, `context/`, and `docs/prd.md` (if present) — e.g. `chore: seed SELCy context bundle` — **before** handing off to `/selcy-implement 00-project-setup`. `verify-gate.py --mode bootstrap` and `--mode pre-build --feature 00` mechanically enforce this seed commit so a framework initializer can never permanently wipe contracts.

Report, in plain language:
- What was written (file list, counts).
- Which features needed extra questions versus which were resolved from the interview (so you know where the skill decided for you, and can object).
- Any decision it flagged as weakly supported (an answer inferred rather than asked).
- The exact next step: open a new chat, run `/selcy-implement 00-project-setup` (it scaffolds the project, cleans the boilerplate, sets up the GitHub repo when one was given, and performs the first deploy when Stage 5c asked for it), then continue with feature 01.

Keep it short. The report is a handoff, not a summary of the project.

## Change mode

The third door. `/selcy-sdd` creates a bundle, `/selcy-audit` inherits one, and `change` **modifies** a project that already has one: your own project after the first build, or a repo you cloned and want to change freely.

It exists because no skill in the loop handles a deliberate change. `/selcy-audit`'s one rule is *the code is the source of truth, never invent*, which is the opposite of an intentional change. `/selcy-grill` settles one decision and writes one line to a standards file, but it does not plan a change that spans surfaces, and it does not look ahead to what the change will break. `/selcy-implement` builds one feature spec and has no concept of editing code that already exists.

**The freedom is in choosing the target, not in how it executes.** You may name anything in the repo, including core internals. What keeps that safe is not a smaller scope, it is knowing what else the change will hit before you touch it. That is what the blast radius is for.

**One change per spec, one spec per chat.** The same rule as features. A change that touches three surfaces is three change specs, each with its own chat, so a mistake in one never reaches the others. You may change anything you like, as many times as you like — just not all at once.

### Step 0: Route and confirm the target

Read `AGENTS.md` at the project root, then the context files it names. Then:

- **No bundle exists** → stop. Say which door applies: `/selcy-sdd` for an empty directory, `/selcy-audit` for a codebase that already exists. `change` mode has nothing to read.
- **Bundle exists** → continue. It does not matter who wrote it. A bundle from `/selcy-audit` works the same as one from `/selcy-sdd`.

Ask one question, in plain text: **what do you want to change?** If it was given as an argument, restate it in one line and confirm.

Then name the boundary, one line each: what this change touches, and what it does not. A change with no boundary is a rewrite, and a rewrite is not a change.

### Step 1: Interview the change

Use the `/selcy-grill` discipline on the change itself: the change is a design tree, worked in rounds, each round asking the whole frontier, every question a panel of 2 to 4 concrete options with a one line consequence and exactly one `(recommended)`. Read `interview-guide.md` for the round mechanics before the first question.

**Finding facts is your job.** When a question needs a fact, read the code, the config, or the bundle. "Which routes read this column" is answered by grep, not by the engineer. Do not ask for anything you could look up.

**The consequences are the interview.** A change that touches auth does not only touch auth; it touches the session store, the middleware, and every route that reads the session. Each of those is a branch of the tree, and each branch is a question: *this change will also affect X — keep it, change it, or break it?* That is the warning the engineer asked for, and it arrives before anything is written, not after.

The interview is done when the frontier is empty. End with one confirmation round: the whole change shown back, every resolved branch with its source, and one question: approve, or change something.

### Step 2: Blast radius

Before writing any spec, read the bundle and compute what else this change will hit. This is the step that makes a change to core internals safe, and it is the reason this mode exists.

For each surface the change touches, check it against every bundle file and every feature spec that names it:

| Check | Question |
| --- | --- |
| `data-model.md` | Which entities, fields, or indexes does this change add, alter, or remove? Which specs reference them? |
| `architecture-standards.md` | Does this change cross a module boundary the standards file names, or move work between modules? |
| `security-standards.md` | Does this change touch auth, authorization, validation, or secrets? Which specs inherit the rule it changes? |
| `error-handling.md` | Does this change alter the error shape or a category every server action inherits? |
| `testing-standards.md` | Which surfaces does this change touch that the testing standards require covered? |
| `architecture-context.md` | Does this change add, remove, or rename an env var, invariant, or stack entry? |
| `ui-context.md` | Does this change alter tokens, typography, or component conventions other features inherit? |
| Every feature spec | Does this change alter a surface another spec describes as built? |

**Every item in the blast radius carries three things, and an item missing any of them is not finished:**

- **Consequence** — what the change does to that surface, stated plainly. Name the file and the line or section.
- **Solution** — the concrete step that keeps the repo working. A command (`/selcy-sdd specs 03-customers-projects`, `/selcy-sync`), or a named edit to a standards file. Not a principle, not a best practice — a step the engineer can run.
- **Prevention** — what to do **before** the change so the breakage never happens. This is where the honest warning lands: when the blast radius touches a surface with no test coverage, say so and name the surface, and recommend `/selcy-test` for that surface **before** the change, not after. A surface with no tests is a surface where a breakage is invisible until production.

**A blast radius item with no solution is a stop condition.** Report it and ask; do not write the spec around it.

### Step 3: Write the change spec

**Enforce atomic split / blast-radius limits before writing.** Just like greenfield Step 4, an oversized change spec turns into a multi-hour debug marathon. Split the change into lettered atomic change specs (`NNa-change-<part>.md`, `NNb-change-<part>.md`, `NNc-change-<part>.md` — disjoint `## Touches`, explicit `## Depends-On`, never renumbering existing specs) whenever **any** trigger fires:

- **More than one module or route-group deletion/rewrite** (e.g., removing `/admin/*`, rewriting `/onboarding`, and adding `/users` in the same spec).
- **Estimated blast radius `> ~15` files** (excluding vendored artifacts and lockfiles) or spanning `>= 4` top-level code directories.
- **Mixes schema/seed rewrites + major UI deletion/addition + E2E overhaul** in a single worker run.
- **`> 8` `## Check When Done` items or `> 180` lines.**

One file per atomic slice, `context/feature-specs/NN-change-<kebab-name.md>` (or `NNa-change-<kebab-name>.md`), using `templates/change-spec.md`. It carries everything a feature spec carries — the minimum density floor from Step 2 above applies, including `## Scope Limits` with at least one deferred item — plus two sections a change owns and a feature does not:

- **`## What This Changes`** — per surface, the status quo and the new state. "The `/api/customers` endpoint currently returns X; after this change it returns Y." Written so the engineer can see the delta without diffing the code.
- **`## Blast Radius`** — the items from Step 2, each with its Consequence, Solution, and Prevention. List any `context/*.md` standards file this change intentionally updates here (or in `## Touches`) so `verify-gate.py` distinguishes authorized contract syncs from unintended drift.

**`## Check When Done` must include at least one item that proves existing behavior still works.** A change spec that only verifies the new behavior has not proven the repo did not break. Name the existing surface and the behavior to observe on it. This is what lets `/selcy-check verify` catch a regression without any change to that skill.

Numbering: the next free number, never renumber existing specs. A change spec is a peer of a feature spec — `/selcy-implement` builds it the same way, in its own chat.

### Step 4: Handoff report

Report, in plain language:

- The change as one line.
- The blast radius, grouped: which specs and standards files this change makes stale, and the exact command to regenerate each.
- Which surfaces have no test coverage and should get `/selcy-test` **before** the change.
- The exact next step: a new chat running `/selcy-implement <NN>`.

Then run `/selcy-sync` or tell the engineer to, because a change that touched a standards file may have made other specs stale, and that is what catches it.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "The user's prompt is detailed enough — I'll skip the interview and generate `context/` right away." | Skipping frontier rounds silently invents auth, money, error-handling, and branching rules that surface as expensive rework during builds. |
| "This looks small, so I'll auto-pick `/selcy-sdd lite` without asking." | Tier selection is always the engineer's choice, never silently inferred. |
| "I'll overwrite the existing root `AGENTS.md` with the generated template." | Never clobber a human-authored `AGENTS.md` without the generated marker and explicit approval. |
| "I'll leave branch strategy and `Check When Done` commands vague so the builder can decide." | Vague checks cannot fail and unsettled branch rules block unattended orchestrator runs. Pin both at planning time. |

## Red Flags

- Generating `context/` files before the confirmation round approves the full design tree.
- Writing `## Check When Done` items as opinions ("code is clean") instead of runnable terminal commands.
- Renumbering existing feature specs in `change` mode or writing application code inside `/selcy-sdd`.

## Verification

- [ ] All required frontier stages resolved with the engineer (zero silently invented stack, auth, env var, or branch rules).
- [ ] Generated `context/` files match every manifest entry in `progress-tracker.md` (`## Context Bundle State`), and root `AGENTS.md` carries the generated marker.
- [ ] Every feature spec's `## Check When Done` agrees with `testing-standards.md` and `architecture-context.md` (including `## Production Readiness Targets`).
- [ ] Initial seed commit (`AGENTS.md`, `context/`, and `docs/prd.md` if present) created in git before `00-project-setup` (unless `--no-git` was explicitly chosen).
- [ ] `verify-gate.py "<project-dir>" --mode bootstrap` passes on the generated bundle.
