# Batch Mode — `/selcy-design full`

`/selcy-design full` designs every UI feature's screens in one session — **once per project**, after `/selcy-sdd` (or `/selcy-audit`) writes the `context/` bundle and **before** the first `/selcy-implement` run. It replaces per-feature `/selcy-design NN` runs rather than supplementing them.

## The Upfront Trade-Off (Mandatory Gate)

Per-feature design draws feature 05 **after** feature 03 is built, so 05's mockup reflects the real data model 03 shipped. Batch mode draws 03 and 05 together before any code exists, so 05 reflects what the spec *predicted* about 03. If a later build alters the data model, downstream mockups go stale and must be redrawn.

What batch mode buys in exchange: one holistic review across the entire product surface, guaranteed token consistency across all screens by construction, and zero design-vs-build context switching per feature.

**Never start batch mode on a silent assumption.** Always present this trade-off first and wait for the engineer's explicit choice.

## Step F0: Pre-Batch Gate

1. **Specs present?** Confirm `context/feature-specs/` exists and contains numbered specs. If missing, stop and name `/selcy-sdd` (or `/selcy-audit`).
2. **Backend recorded?** Read `context/ui-context.md` for `design backend:`. If missing (or set to retired `pen` / `pen.dev`), run the backend detection + confirmation panel from `SKILL.md` first and record the ratified backend before continuing.
3. **UI features exist?** Scan all feature specs for `## Design Reference`. If **zero** specs carry `## Design Reference`, stop and report cleanly that this product requires no mockups (not an error).
4. **Confirm the batch choice (if `design cadence: upfront-all` is not already ratified in `context/ui-context.md`):** list all `N` specs carrying a non-empty `## Design Reference` (number + name), state the staleness-vs-overview trade-off above, and ask one decision panel:
   - **Batch all `N` features upfront now (`/selcy-design full`, recommended default)** — generate every UI prototype in one warm session, approve once, then run builds uninterrupted.
   - **Per-feature inside the loop (`/selcy-design NN`)** — for exploratory products whose data model is expected to reshape mid-build.
   Continue when `design cadence: upfront-all` is already ratified or the engineer selects batch mode.

## Step F1: Kickoff

Run Step 1 (Design Kickoff) from `SKILL.md` once if no `open-design project id:` is recorded yet:

1. Settle the three Visual Identity decisions (domain-grounded palette/typography, AI-cluster calibration, one bold gesture) unless `context/ui-context.md` already defines concrete tokens.
2. Create the single Open Design project (`create_project`), record `open-design project id:` in `context/ui-context.md` and `design/00-kickoff.md`, and generate the navigation shell screen.
3. Export the kickoff `previewUrl` + PNG screenshot and wait for engineer approval **before** generating feature screens — changing the shell or tokens after 10 screens exist is expensive rework.

## Step F2: Design Each UI Feature Sequentially

Process each spec carrying `## Design Reference` in feature-number order, **completing one feature completely before starting the next** (never interleave screens across features):

1. Read the feature spec's `## Design Reference`, `context/ui-context.md`, and the `design/NN-*.md` notes already produced earlier in this batch (cross-feature consistency is critical because no build feedback intervenes).
2. Apply the Quality Bar from `SKILL.md` (Impeccable, installed companion UI skills, or portable built-in baseline, [magicui-components/README.md](magicui-components/README.md), and at least one pre-declared reference pattern from [design-inspiration.md](design-inspiration.md)).
3. Execute the screen runs via [open-design-backend.md](open-design-backend.md) (Steps C4–C5), [impeccable-backend.md](impeccable-backend.md) (Steps I2–I4), or [static-html-fallback.md](static-html-fallback.md), link `design/NN-<slug>-ref.html`, capture `design/NN-<slug>.png`, run the Reference Gate and [check-design-artifact.py](../scripts/check-design-artifact.py) (`--strict-tokens` plus `--with-impeccable` when installed) until exit `0` (up to 2 fix iterations via `start_run` in Open Design mode), resolve cross-breakpoint inconsistencies, and update `design/<project>-ref.html`.
4. **Stop on first hard failure.** If the backend errors out, a gate fails unrecoverably, or an unresolvable spec contradiction surfaces, stop immediately and report which feature halted the batch. Never skip ahead hoping later features succeed; after the engineer resolves the blocker, resume from that feature.

## Step F3: Write Per-Feature Notes and Tracker Entries

For each completed feature:

- Write `design/NN-<slug>.md` with every required field listed in `SKILL.md` (`Output: design/NN-<slug>.md`).
- Append one line under `## Design` in `context/progress-tracker.md`:
  `_feature NN designed, artifacts at design/NN-<slug>.md + design/NN-<slug>-ref.html_`

## Step F4: Single Combined Surface Review

Present the complete surface to the engineer in one structured handoff:

1. Combined per-feature summary of `design/NN-*.md` notes, resolved cross-screen inconsistencies, declared reference patterns, and ready-made components.
2. The product surface index (`design/<project>-ref.html`).
3. Every `design/NN-<slug>.png`, `design/NN-<slug>-ref.html`, and active `previewUrl`, **one path per line**.
4. A one-line reminder of the batch contract: these mockups reflect the written specs prior to code; any feature build that alters the data model requires checking subsequent mockups for staleness.

Wait for the engineer to approve, request targeted revisions (re-run Step F2 only for affected features), or reject.

## Step F5: Return to the Build Loop

Once approved, hand off to `/selcy-implement NN` (one feature per new chat, in dependency order). When `/selcy-orchestrator` drives the build, its pre-build design gate sees `design/NN-*.md` plus the `## Design` line in `context/progress-tracker.md` and skips re-running `/selcy-design` automatically.
