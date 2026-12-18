# Impeccable Prototype Backend (`impeccable-prototype`)

Use this backend when **Open Design MCP is not installed or unavailable** (or when the team prefers a local, account-free prototyping engine) and the engineer ratifies `design backend: impeccable-prototype` in `context/ui-context.md`.

Powered by **[Impeccable](https://github.com/pbakaus/impeccable)** (Apache-2.0 — design vocabulary, surface modes, craft floor, 24 steering commands, and a 63-rule zero-LLM anti-slop detector). Impeccable works across Claude Code, OpenCode, Codex, Cursor, Gemini CLI, GitHub Copilot, Antigravity, Hermes Agent, and other Agent Skills clients with no account or MCP daemon required.

> **Authority rule (`context/ui-context.md` wins):** In SELCy, `context/ui-context.md` is the ratified one-way source of truth for palette, typography, radii, and product constraints. Impeccable's own rule (*"The brief wins"*) agrees: honor every pinned SELCy token and constraint, and use Impeccable's surface modes, craft floor, steering vocabulary, and 63-rule detector to elevate layout, hierarchy, contrast, and responsive polish.

## Installing Impeccable (One-Time, Zero Account)

From the project root (or globally for your coding agent):

```bash
npx impeccable install
```

Alternatively, install directly from GitHub (`https://github.com/pbakaus/impeccable.git`) or link a local checkout with `impeccable link`.

`../scripts/check-design-artifact.py` auto-discovers the installed CLI in this order (no hardcoded paths):
1. `$IMPECCABLE_BIN` environment variable
2. `impeccable` on `PATH`
3. Project-local `.agents/skills/impeccable/scripts/impeccable` (or `.cmd` on Windows) / `.claude/skills/impeccable/scripts/impeccable`
4. User-global `~/.agents/skills/impeccable/scripts/impeccable` (or `.cmd`) / `~/.claude/skills/impeccable/scripts/impeccable`

If Impeccable is not installed yet and the engineer does not want to install it, offer [static-html-fallback.md](static-html-fallback.md) (`static-html-fallback`) or `DECLINED` mode explicitly — never degrade silently.

## Step I0: Bridge SELCy Context and Surface Mode

1. **Read SELCy contracts first:** `context/ui-context.md`, `context/project-overview.md`, `context/feature-specs/NN-<slug>.md` (`## Design Reference`), and prior `design/00-kickoff.md` / `design/NN-*.md` notes.
2. **Pick the Impeccable Surface Mode** for the target screen (record it in `design/00-kickoff.md` and `design/NN-<slug>.md`):
   - **Operate** (dashboards, dispatch consoles, admin tools, editors, forms, settings): task completion, scanability, native affordances, and density outrank ornament; visual world contributes type, palette, density, and one signature move.
   - **Persuade** (landing pages, pricing, onboarding, campaigns): bold visual direction built around one focal composition.
   - **Read** (docs, reports, changelogs, knowledge bases): reading measure (`65–75ch`), typographic hierarchy, comprehension first.
   - **Experience** (portfolios, showcases, interactive media): let the artifact lead from the first viewport.
3. **Load Impeccable's playbooks on demand:**
   - Read `<impeccable-dir>/reference/craft-floor.md` immediately before authoring prototype HTML/CSS.
   - Load `<impeccable-dir>/reference/mode-operate.md` (or the matching mode guide) and `<impeccable-dir>/reference/shape.md` when layout/UX direction is still open.
   - If the project already maintains root `PRODUCT.md` / `DESIGN.md`, keep them aligned with `context/ui-context.md` (never let stale `DESIGN.md` overwrite ratified SELCy tokens).

## Step I1: Kickoff (`design/00-kickoff.md`, Once per Project)

Before the first feature screen:
1. Settle the three Visual Identity decisions from `SKILL.md` plus the chosen **Impeccable Surface Mode** and **one signature move** (for example: high-contrast bay status plates, timetable column rhythm, or asymmetric header band).
2. Confirm every ratified hex token in `context/ui-context.md` passes **WCAG AA contrast** (`>= 4.5:1` body/button text, `>= 3:1` large text) — flag any borderline token (such as white text on mid-amber) for `/selcy-sync` before baking it into screens.
3. Record `design backend: impeccable-prototype` in `context/ui-context.md` and document kickoff decisions in `design/00-kickoff.md`.

## Step I2: Author Compact Prototype (`design/NN-<slug>-ref.html`)

Write a clean, high-craft, self-contained HTML+CSS prototype directly at `design/NN-<slug>-ref.html`:

1. **Compact size budget (`~200–350` lines, `<= 25 KB`):** demonstrate the complete visual contract, exact tokens, responsive breakpoints, and key states (`default`, `active`, `alert/error`, `empty`) without writing a bloated multi-thousand-line pseudo-production app inside the mockup.
2. **Strict token binding:** declare `:root { ... }` CSS custom properties matching the exact hex colors, typography, radii, and spacing in `context/ui-context.md`. Zero external framework CDNs (`tailwindcss`, `unpkg`, `jsdelivr`, `cdnjs`).
3. **Impeccable Craft Floor compliance:**
   - No eyebrow/kicker labels above headings, no nested cards, no ghost cards combining a 1px border with heavy soft shadows, no unratified gradient text or decorative blur.
   - Theme browser defaults from the palette (`::selection`, `:focus-visible`, `accent-color`, `font-variant-numeric: tabular-nums` for data/IDs/metrics).
   - Use crisp inline SVG icons with consistent stroke weight (zero emoji icons) and realistic domain data (zero `Lorem ipsum` / `John Doe`).
4. **Structural HTML hygiene (prevents downstream builder bugs):**
   - Include an inline SVG data-URI `<link rel="icon" href="data:image/svg+xml,...">` so browser probes emit zero `404 /favicon.ico` console errors.
   - Keep `<table>` `<thead>` column counts strictly equal to every `<tbody>` row's `<td>` count (never hide extra mobile-only `<td>` cells inside desktop rows; fold responsive metadata into nested `<div>` blocks inside an existing cell).
   - Provide explicit `@media (max-width: 768px)` reflow rules for `390px` mobile with zero horizontal overflow (`scrollWidth <= clientWidth`) and `>= 40px` touch targets on buttons/inputs.

## Step I3: Capture Breakpoint PNGs & Run the Dual Mechanical Gate

1. **Render desktop (`1360x900`) and mobile (`390x844`) PNG screenshots** using `../scripts/link-design-artifact.py --screenshot-only` (or `impeccable shot`):

```bash
python3 <skill-dir>/scripts/link-design-artifact.py \
  --project-dir "<project-dir>" \
  --artifact "design/NN-<slug>-ref.html" \
  --screenshot "design/NN-<slug>.png" \
  --screenshot-only --width 1360 --height 900

python3 <skill-dir>/scripts/link-design-artifact.py \
  --project-dir "<project-dir>" \
  --artifact "design/NN-<slug>-ref.html" \
  --screenshot "design/NN-<slug>-mobile.png" \
  --screenshot-only --width 390 --height 844
```

Alternatively, with Impeccable's bundled screenshotter:

```bash
<impeccable-dir>/scripts/impeccable shot design/NN-<slug>-ref.html --viewport 1360x900,390x844 --full --out design/
```

2. **Write `design/NN-<slug>.md`** starting with:
   - `design backend: impeccable-prototype`
   - `quality bar: companion (impeccable) + check-design-artifact.py`
   - `surface mode: <Operate|Persuade|Read|Experience>`
   followed by all seven required sections (`Frame index`, `Tokens used`, `Intentional cross-breakpoint differences`, `Ready-made components`, `References used`, `Undrawn states`, `Artifact locations`).
3. **Run the combined mechanical gate** (`check-design-artifact.py` automatically invokes `impeccable detect --json` when `design backend: impeccable-prototype` is set):

```bash
python3 <skill-dir>/scripts/check-design-artifact.py "<project-dir>" --feature <NN> --strict-tokens --with-impeccable
```

- Fix every SELCy violation (anti-slop, table column mismatch, token alignment, missing fields/PNGs) until exit `0`.
- Inspect every Impeccable 63-rule finding (`impeccable.primary` and `impeccable.advisory`, especially WCAG AA `low-contrast`, layout density, and typography hierarchy). Fix genuine defects directly in `-ref.html`; if a finding intentionally reflects a ratified `context/ui-context.md` rule (for example a deliberately ratified warm stone ground), waive it explicitly with an inline comment:
  `<!-- impeccable-disable cream-palette -- ratified warm stone #F4F2ED in context/ui-context.md -->`
- Add `--strict-impeccable` when you want unwaived primary Impeccable findings to fail the gate mechanically.

## Step I4: Targeted Steering & Critique (Optional, Max 2 Rounds)

When the prototype passes mechanical checks but the engineer asks for visual iteration, map the feedback to Impeccable's focused playbooks instead of vague rewrites:

| Feedback / Need | Impeccable Command Playbook |
| --- | --- |
| "Too generic / safe" | `bolder` or `colorize` |
| "Too noisy / busy" | `quieter` or `distill` |
| "Spacing / alignment feels off" | `layout` or `typeset` |
| "Mobile 390px feels cramped" | `adapt` |
| "Copy / error messages are vague" | `clarify` or `harden` |
| "Needs a structured UX or a11y pass" | `critique` or `audit` |
| "Final pre-handoff shine" | `polish` |

Re-capture PNGs and re-run `../scripts/check-design-artifact.py` after any steering edit.

## Step I5: Update Index, Tracker, and Hand Off

1. Update `design/<project>-ref.html` so the index links every designed screen.
2. Append one line under `## Design` in `context/progress-tracker.md`:
   `_feature NN designed (impeccable-prototype), artifacts at design/NN-<slug>.md + design/NN-<slug>-ref.html_`
3. Hand the `-ref.html` path, desktop/mobile PNG paths, and mechanical gate summary to the engineer for approval before `/selcy-implement NN` runs. Downstream `/selcy-implement`, `/selcy-check`, and `verify-gate.py` read the exact same files with zero special-casing.

## Using Impeccable Alongside Open Design MCP or `/selcy-check`

Even when a project uses `open-design` / `open-design-windows` as its primary backend, Impeccable adds two high-leverage checks:
- **Post-run Open Design audit:** pass `--with-impeccable` to `../scripts/check-design-artifact.py` on linked Open Design HTML artifacts, and turn any findings into concrete `start_run` fix prompts (still never hand-editing Open Design HTML).
- **Post-build live render audit (`/selcy-check`):** run `impeccable detect http://127.0.0.1:<port> --viewport 390x844 --json` against the running app during verification or milestone review to catch live WCAG contrast, overflow, and hierarchy regressions mechanically.
