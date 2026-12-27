---
name: selcy-design
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, AskUserQuestion
description: "Generates per-feature UI mockups through Open Design MCP, Impeccable (impeccable-prototype when no MCP is available), or static-html-fallback from a feature spec's ## Design Reference and context/ui-context.md tokens, enforcing mechanical anti-slop, table-structure, and reference-pattern gates, linking design/NN-<slug>-ref.html, capturing PNG screenshots, and writing design/NN-<slug>.md. Use before /selcy-implement whenever a feature spec carries a ## Design Reference, or run /selcy-design full once upfront for batch whole-surface design on a stable data model."
---

# selcy-design — Design Worker for the SELCy Loop

## Overview

The visual-contract half of a UI feature. `/selcy-sdd` writes the spec; this skill produces the approved mockup (via Open Design MCP, **Impeccable**, or zero-dependency static HTML); `/selcy-implement` builds to that visual contract. By default (`design cadence: upfront-all`), `/selcy-design full` generates the entire UI surface upfront in one warm session for a single human approval before implementation begins; `per-feature` mode (`/selcy-design NN`) remains available when the data model is expected to evolve mid-build.

## When to Use

- Once upfront as `/selcy-design full` (recommended default under `design cadence: upfront-all`) after `/selcy-sdd` (or `/selcy-audit`) and before any build so the engineer reviews and approves all UI prototypes together (load [references/batch-mode-full.md](references/batch-mode-full.md)).
- Before `/selcy-implement NN` under `design cadence: per-feature` for any feature (or atomic sub-feature such as `02a`, `04c`) whose `context/feature-specs/NN-*.md` carries a non-empty `## Design Reference` section (one feature per chat, never two).

**When NOT to use:**

- The feature spec has no `## Design Reference` section (API-only or build-direct projects need no mockup; stop cleanly in Step 0).
- Implementing application code (`/selcy-implement`) or editing `context/ui-context.md` tokens directly (`/selcy-grill` + `/selcy-sync`).

## Inputs

1. `context/feature-specs/NN-<name>.md` — `## Design Reference` names required screens, breakpoints (`1360` desktop, `390` mobile, `820` tablet when requested), and candidate components.
2. `context/ui-context.md` — colors, typography, radius, component conventions, `design backend:`, `design cadence:` (`upfront-all` or `per-feature`), and `open-design project id:`.
3. The project's single Open Design project (`projectId`), appended to across features and never replaced per screen.
4. Prior `design/00-kickoff.md` and `design/NN-*.md` notes for cross-feature consistency.

## Pre-Generation Gates (All Three Must Pass Before Step 2)

Every check below reports what was inspected, what was observed on disk or in the MCP session, and the resulting decision. "Assumed available" is an unrun check.

### 1. Backend Gate — Open Design MCP, Impeccable Prototype (No-MCP), or Static HTML Fallback

This skill supports a clear backend hierarchy so teams can ship high-craft visual contracts with or without an MCP server:
- **Open Design via MCP (`open-design` on Linux/macOS or `open-design-windows` on Windows):** dedicated MCP mockup generator — read [references/open-design-backend.md](references/open-design-backend.md) and [references/open-design-known-gotchas.md](references/open-design-known-gotchas.md).
- **Impeccable Prototype (`impeccable-prototype`, recommended when no Open Design MCP is available):** local, zero-account design-director workflow powered by **[Impeccable](https://github.com/pbakaus/impeccable)** (Apache-2.0 — surface modes, craft floor, 24 steering commands, and 63-rule `impeccable detect` scanner) — read [references/impeccable-backend.md](references/impeccable-backend.md).
- **Static HTML Fallback (`static-html-fallback`):** zero-dependency self-contained HTML prototype governed by SELCy's built-in rules and `scripts/check-design-artifact.py` when neither Open Design MCP nor Impeccable is installed — read [references/static-html-fallback.md](references/static-html-fallback.md).

1. **If `design backend:` is already in `context/ui-context.md`:**
   - Value is `open-design` or `open-design-windows` → verify `mcp__open_design__list_projects` responds, then use it verbatim.
   - Value is `impeccable-prototype` → verify Impeccable skill/CLI availability and follow [references/impeccable-backend.md](references/impeccable-backend.md), labeling every `design/NN-*.md` with `design backend: impeccable-prototype`.
   - Value is `static-html-fallback` → follow [references/static-html-fallback.md](references/static-html-fallback.md) and label every `design/NN-*.md` with `design backend: static-html-fallback`.
   - Value is `pen` or `pen.dev` (retired legacy backend) → **stop and re-ask**. Tell the engineer `pen.dev` is retired, run detection below, ask for confirmation, and update the line via `/selcy-sync` (never silently swap).
2. **If `design backend:` is not yet recorded:** detect the OS (`Linux`, `macOS`, or `Windows` including `MINGW*`/`MSYS*`), test whether `mcp__open_design__list_projects` responds, and check whether Impeccable is installed (`.agents/skills/impeccable`, `~/.agents/skills/impeccable`, `~/.claude/skills/impeccable`, or `impeccable` on `PATH`). **Always present explicit backend choices** (never silently lock into Open Design without offering local alternatives, and never degrade silently):
   - **Condition A — Open Design MCP responds:** present all four choices:
     (a) **`open-design`** on Linux/macOS or **`open-design-windows`** on Windows (`(recommended for MCP visual exploration)` — guarded by the 2-retry / 6-minute `503` circuit-breaker in [references/open-design-backend.md](references/open-design-backend.md)),
     (b) **`impeccable-prototype`** — fast local HTML+CSS (~3–5 min/screen) + 63-rule `impeccable detect` WCAG AA audit ([references/impeccable-backend.md](references/impeccable-backend.md); note whether Impeccable is already installed or installable via `npx impeccable install`),
     (c) **`static-html-fallback`** — zero-dependency self-contained local HTML+CSS prototype ([references/static-html-fallback.md](references/static-html-fallback.md)), or
     (d) **`DECLINED`** mode below.
   - **Condition B — Open Design MCP missing or unresponsive on any OS:** present all four choices:
     (a) **`impeccable-prototype`** (`(recommended when Impeccable is installed or installable)`) — use [references/impeccable-backend.md](references/impeccable-backend.md) (`npx impeccable install` if not yet present) for craft-floor prototyping, responsive PNGs, and 63-rule `impeccable detect` verification,
     (b) **`static-html-fallback`** (`(recommended on offline or zero-dependency hosts)`) — zero-dependency local HTML+CSS prototype ([references/static-html-fallback.md](references/static-html-fallback.md)),
     (c) start or install Open Design MCP first (see `Step C0` in [references/open-design-backend.md](references/open-design-backend.md) for the port `7456` proxy check on Windows), or
     (d) **`DECLINED`** mode below. Never silently fabricate `design/NN-*.md` pretending Open Design ran.
   Ask once per project, then record `design backend: <value>` in `context/ui-context.md`.

**`DECLINED` mode (engineer explicitly skips design):** allowed only when the engineer chooses it intentionally. Write `design/NN-<slug>.md` titled `DECLINED — design skipped, no frame to compare against` stating who declined, when, and why; leave artifact and quality-bar fields empty (never fill template boilerplate claiming gates ran); and surface plainly in the handoff that `/selcy-check review` will have **no reference frame** for render verification on this feature.

### 2. Quality-Bar Gate (Impeccable, Companion Skills, or Portable Mechanical Baseline)

Check which UI quality-bar skills are installed in the active agent profile before Step 2:
- **Impeccable (`https://github.com/pbakaus/impeccable`, recommended):** load `<impeccable-dir>/reference/craft-floor.md` + matching surface mode (`Operate`, `Persuade`, `Read`, `Experience`), run `scripts/check-design-artifact.py --with-impeccable` (63 deterministic rules including WCAG AA contrast), use Impeccable steering verbs (`polish`, `bolder`, `quieter`, `distill`, `layout`, `adapt`, `clarify`, `critique`, `audit`), and record `quality bar: companion (impeccable) + check-design-artifact.py` in `design/NN-<slug>.md`.
- **Legacy companion profile:** `antislop`, `antislop-ui`, `antislop-layoutmobile` (for `390px` frames), `antislop-copywriting`, and `ui-ux-pro-max` (queried via `<ui-ux-pro-max-dir>/scripts/search.py --domain <style|color|chart|ux|typography|gsap> "<query>"`).
- **Portable built-in baseline (no companion UI skills installed):** do **not** claim companion coverage; proceed only with the engineer's acknowledgement (or headless `static-html-fallback`), apply the Visual Identity & Anti-Slop rules in this file directly, enforce `scripts/check-design-artifact.py` mechanically, and record `quality bar: built-in + check-design-artifact.py` in `design/NN-<slug>.md`.

### 3. Reference Shelf Gate

Verify before Step 2 that the reference shelf is readable:
- Bundled references in this skill: [references/design-inspiration.md](references/design-inspiration.md) and [references/magicui-components/README.md](references/magicui-components/README.md) (64 component JSON specs).
- Optional external reference clones when configured on the host: `$SELCY_DESIGN_REFS`, `$HERMES_DESIGN_REFS`, or `~/.hermes/profiles/selcy/cache/design-refs/`. If a required external reference directory is configured or requested by the spec and unreadable, **stop and report** rather than bypassing the Reference Gate.

## Visual Identity & Quality Bar

### Visual Identity (Once per Project, at Kickoff)

Before the first screen exists, `design/00-kickoff.md` settles why this product looks like *this* product rather than generic AI output:

1. **Ground in the product domain, never a generic palette.** Derive colors, typography, and density from the domain (an audit console feels like financial tooling, not a consumer SaaS landing page). Ask the engineer if `context/ui-context.md` and the spec leave visual direction open.
2. **Calibrate against common AI clusters.** Recognize default AI habits — warm cream + serif + terracotta, near-black + acid-green, zero-radius broadsheet hairlines, uniform rounded SaaS card grids, or tracked-out ALL-CAPS eyebrow labels above every heading — and choose deliberately with a stated reason rather than defaulting by habit.
3. **Spend boldness in one place.** Pick one signature gesture per product (expressive display typography, one saturated accent, or an asymmetric grid) plus concrete tokens: 4–6 named hex values, 1–2 font families with roles, and a one-sentence layout concept.

### Cross-Screen & Anti-Slop Rules (Every Feature)

- **Resolve cross-breakpoint inconsistencies here, never in `/selcy-implement`.** One artifact per breakpoint is the visual truth. Any intentional difference across desktop/mobile (e.g. column status chips on desktop, horizontal row on mobile) is documented with its reason in `design/NN-<slug>.md`; unintentional mismatches are regenerated before handoff. States not drawn (`loading`, `empty`, `error`) are listed explicitly so the builder inherits them from `context/ui-context.md`.
- **References are mandatory input, not a last resort.** Before calling `start_run` in Step 2, declare **at least one concrete pattern** (`source + specific block/pattern + why`) from [references/design-inspiration.md](references/design-inspiration.md) or [references/magicui-components/README.md](references/magicui-components/README.md) and use it to structure the prompt.

## Execution Workflow (Per-Feature Mode)

If invoked as `/selcy-design full`, stop here and follow [references/batch-mode-full.md](references/batch-mode-full.md) instead.

### Step 0: Route

1. Confirm `context/feature-specs/NN-<name>.md` carries `## Design Reference`. If absent → stop cleanly; this feature needs no design pass.
2. Run the three **Pre-Generation Gates** above.
3. Route by ratified `design backend:`:
   - `impeccable-prototype` → follow [references/impeccable-backend.md](references/impeccable-backend.md) (Steps `I0–I5`).
   - `static-html-fallback` → follow [references/static-html-fallback.md](references/static-html-fallback.md).
   - `open-design` or `open-design-windows` → read [references/open-design-backend.md](references/open-design-backend.md). If `open-design project id:` is not yet recorded in `context/ui-context.md` → run **Step 1 (Design Kickoff)** first; otherwise proceed directly to **Step 2**.

### Step 1: Design Kickoff (Once per Project)

1. Settle the three **Visual Identity** decisions above (reusing existing `context/ui-context.md` tokens when already ratified).
2. Run Steps `C0–C3` in [references/open-design-backend.md](references/open-design-backend.md): verify MCP + daemon auth, call `create_project(name: "<project-slug>")`, and record `open-design project id: <projectId>` in both `context/ui-context.md` and `design/00-kickoff.md`.
3. Run one `start_run` for the **navigation shell and core primitives** (header, sidebar, mobile bottom nav, button/input/badge/card tokens).
4. Link and screenshot the kickoff shell via `scripts/link-design-artifact.py`, write `design/00-kickoff.md` (including visual identity decisions), and send `previewUrl` + PNG + `agentMessage` to the engineer for approval **before** designing or building feature screens.

### Step 2: Design the Feature

1. Read the feature spec's `## Design Reference`, `context/ui-context.md`, and prior `design/NN-*.md` notes.
2. Pre-declare at least one reference pattern (`source + specific block/pattern + reason`) for each screen.
3. Generate each screen and requested breakpoint via `Step C4` in [references/open-design-backend.md](references/open-design-backend.md) — **one screen per `start_run`**, passing `ui-context.md` tokens and verbatim anti-slop rules in the prompt, polling `get_run` every 30–60s until terminal.
4. **Reference Gate (post-run):** read the generated HTML via `get_artifact(project: "<projectId>", entry: "<artifactPaths[0]>")` and verify mechanically that the pre-declared component or layout pattern actually appears in the markup (cite where it appears). If missing, iterate with a new `start_run` naming the discrepancy (up to 2 fix rounds; report any remaining gap as an owed decision at handoff without silently editing HTML).
5. **Post-Run Anti-Slop & Contract Gate (mechanical check):** after linking `-ref.html`, capturing PNGs, and writing `design/NN-<slug>.md`, run:
   ```bash
   python3 <skill-dir>/scripts/check-design-artifact.py "<project-dir>" --feature <NN> --strict-tokens [--with-impeccable]
   ```
   The script mechanically enforces zero demo JS dialogs (`alert(`, `prompt(`, `confirm(`), zero emoji UI icons in visible markup, zero unratified indigo/violet/purple defaults (`#6366f1`, `#8b5cf6`, `indigo-*`, `violet-*`, `purple-*`) absent from `context/ui-context.md`, zero placeholder copy (`Lorem ipsum`, `John Doe`, `Acme Corp`), zero bare generic CTAs (`Click here`, `Submit`, `Learn more`), zero external framework CDNs in local prototype modes, balanced `<table>` `<thead>`/`<tbody>` column counts, `<link rel="icon">` console hygiene, compact prototype size budget (`<= 25 KB`), token alignment against `context/ui-context.md`, all seven required fields in `design/NN-<slug>.md`, valid `design backend:`, `.png` screenshot presence, and optional 63-rule `impeccable detect --json` auditing (auto-enabled for `impeccable-prototype`).
   On any violation in Open Design mode, re-run `start_run` pointing at the exact violation (max 2 fix rounds; report any residual item as an owed decision at handoff; never hand-edit Open Design HTML). In `impeccable-prototype` or `static-html-fallback` mode, fix the prototype HTML directly and re-run `scripts/check-design-artifact.py` until exit `0`.
6. **Cross-breakpoint consistency check:** compare shared fields and controls across desktop (`1360px`), mobile (`390px`), and tablet (`820px`) artifacts; regenerate (or update local prototype CSS) to fix accidental drift before handoff.
7. **Link `-ref.html` and capture PNG screenshots (`Step C5`):** run `python3 <skill-dir>/scripts/link-design-artifact.py` for each screen to create `design/NN-<slug>-ref.html` and `design/NN-<slug>.png` (use `--screenshot-only` for in-place `impeccable-prototype` / `static-html-fallback` files or secondary breakpoint screenshots), then update `design/<project>-ref.html` so the project index lists every designed screen accurately.

### Step 3: Write `design/NN-<slug>.md` and Update Tracker

Write `design/NN-<slug>.md` starting with `design backend: <open-design|open-design-windows|impeccable-prototype|static-html-fallback>` and `quality bar: <companion (impeccable|...) | built-in> + check-design-artifact.py`, containing every required field:
- **Frame index:** screen names, breakpoints, `artifactCount`, and `artifactPaths` from `get_run`.
- **Tokens used:** hex colors, fonts, and radii from `context/ui-context.md` (any newly proposed token must be flagged for `/selcy-sync`, never edited into `ui-context.md` silently).
- **Intentional cross-breakpoint differences:** each responsive layout difference and its rationale.
- **Ready-made components:** Magic UI / shadcn component names plus verbatim `installation` CLI commands from `references/magicui-components/*.json`.
- **References used:** `source + specific block/pattern + reason` plus where it landed in the artifact.
- **Undrawn states:** `loading`, `error`, `empty` states left to `context/ui-context.md`.
- **Artifact locations:** `projectId`, `artifactRef` (`projectId` + `entryFile`), physical path in `resolvedDir`, `design/NN-<slug>-ref.html` link (noting any cross-drive or copy fallback), `design/NN-<slug>.png`, and ephemeral `previewUrl`.

Then append one line under `## Design` in `context/progress-tracker.md`:
`_feature NN designed, artifacts at design/NN-<slug>.md + design/NN-<slug>-ref.html_`

### Step 4: Handoff (Results First, Suggestions Last)

Delivery is never automatic — end every run with an explicit handoff message:

1. **Proof of work first:** list every `design/NN-<slug>.png`, `design/NN-<slug>-ref.html`, physical `resolvedDir` path, `design/<project>-ref.html` index, `projectId` / `artifactRef`, and `previewUrl` (noting that `previewUrl` lasts only for the current daemon session), **one path per line**.
2. Summarize frames created, cross-breakpoint decisions, ready-made components, and Reference / Anti-Slop gate results.
3. State the exact next step last: `/selcy-implement NN` in a new chat.

## Common Rationalizations

| Excuse | Reality |
| --- | --- |
| "Open Design MCP is down, so I'll silently hand-write `-ref.html` and pretend Open Design ran." | Silent substitution creates a counterfeit visual contract that `/selcy-implement` and `/selcy-check` misread. Stop and ask the engineer to either fix MCP, ratify `design backend: impeccable-prototype` ([references/impeccable-backend.md](references/impeccable-backend.md)), or ratify `design backend: static-html-fallback` ([references/static-html-fallback.md](references/static-html-fallback.md)). |
| "`start_run` is taking 8 minutes with unchanged file mtime; it must be hung, so I'll `cancel_run`." | Open Design runs take 5–30 minutes while the inner agent builds layout/CSS. Check `events.jsonl` growth and keep polling every 30–60s. |
| "There's just one `alert()` in the generated HTML; I'll patch the file directly with `Edit`." | Never hand-edit Open Design artifacts. Enforce fixes via a follow-up `start_run` naming the exact violation so the Open Design project state stays authoritative. |
| "I'll count `../../` by hand or hardcode a Playwright Chromium build number for the screenshot." | Directory depth and Playwright revisions change across hosts and updates. Always use `scripts/link-design-artifact.py`. |
| "I'll open all the full-res PNGs in vision context to inspect them." | Multi-megabyte PNGs blow up context and crash sessions. Inspect HTML via `get_artifact` and use `previewUrl` in a browser when needed. |
| "`ui-context.md` still says `design backend: pen`; I'll silently switch it to `open-design`." | `pen.dev` is retired, and silent substitution violates the engineer-confirmation rule. Report it retired, ask once, and record the new choice. |

## Red Flags

- Creating a new Open Design `projectId` per screen or per feature instead of reusing the project's single `projectId`.
- Calling removed legacy MCP tools (`register_open_design_artifact`, `export_open_design_artifact`, `set_active_design_system`) or `get_artifact` without `entry:`.
- Declaring a vague reference ("used `animata`") without naming the specific block/pattern and verifying its presence in markup.
- Designing two features in a single chat outside an approved `/selcy-design full` run.
- Editing `context/ui-context.md` tokens directly instead of routing token updates through `/selcy-sync`.
- Changing canonical artifact names (`design/NN-*.md`, `design/NN-<slug>-ref.html`, `design/NN-<slug>.png`) relied on by downstream skills.

## Verification

Confirm before closing the chat:

- [ ] `context/ui-context.md` records `design backend:` (`open-design`, `open-design-windows`, `impeccable-prototype`, or `static-html-fallback`) and `open-design project id:` (when using Open Design MCP).
- [ ] Every screen in `## Design Reference` (including requested `390px` / `820px` breakpoints) succeeded on the ratified backend.
- [ ] Reference Gate and `scripts/check-design-artifact.py` (with `--with-impeccable` when Impeccable is installed) both passed (`ok: true`, exit `0`) on the linked `-ref.html` and `design/NN-<slug>.md`, with any residual items disclosed.
- [ ] `design/NN-<slug>-ref.html` and `design/NN-<slug>.png` exist via `scripts/link-design-artifact.py` (or `impeccable shot`), and `design/<project>-ref.html` is updated.
- [ ] `design/NN-<slug>.md` contains all seven required fields, and `context/progress-tracker.md` carries the `feature NN designed` line.
- [ ] Handoff lists all artifact paths one per line, results before next-step advice.

## Portability

Any Agent Skills client on Linux, macOS, or Windows with either Open Design MCP (`mcp__open_design__*`), **[Impeccable](https://github.com/pbakaus/impeccable)** (`npx impeccable install` for `impeccable-prototype` and 63-rule detection), or explicit `static-html-fallback` — plus Python 3 and headless Chromium (Playwright cache or system `chromium`/`chrome`) for `scripts/link-design-artifact.py` and `scripts/check-design-artifact.py`. Optional `$SELCY_DESIGN_REFS` / `$HERMES_DESIGN_REFS` clones are checked at Step 0 and disclosed transparently in `design/NN-<slug>.md`.
