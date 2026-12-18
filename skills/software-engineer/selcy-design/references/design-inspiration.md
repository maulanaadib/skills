# Design Inspiration Shelf — Consult Before Generating

Curated reference sources mapped to concrete UI design questions. Before generating any screen in Step 2, declare **at least one specific pattern** (`source + block/pattern + reason`) from this shelf in `design/NN-<slug>.md` and use its structure, rhythm, or motion in your Open Design prompt.

> **Rule:** adapt structural patterns (section order, hierarchy, motion rhythm) using the project's `context/ui-context.md` tokens — never copy raw markup or foreign palettes verbatim. `21st.dev` (paid) and `reactbits` (React-locked) are intentionally excluded.

## Bundled & Local Reference Repositories

Local reference clones (when installed on the host) live under `$SELCY_DESIGN_REFS`, `$HERMES_DESIGN_REFS`, or `~/.hermes/profiles/selcy/cache/design-refs/<repo-name>`. Bundled Magic UI component specs ship directly with this skill under `magicui-components/` ([magicui-components/README.md](magicui-components/README.md)).

### `impeccable` (`pbakaus/impeccable`, Apache-2.0) — craft floor, steering vocabulary & 63-rule detector
First-class design-director companion (`npx impeccable install`, `https://github.com/pbakaus/impeccable`) providing surface modes (`Operate`, `Persuade`, `Read`, `Experience`), `craft-floor.md` bans, 24 steering/review playbooks (`polish`, `bolder`, `quieter`, `distill`, `layout`, `adapt`, `clarify`, `critique`, `audit`), and a zero-LLM 63-rule anti-slop & WCAG AA contrast detector (`impeccable detect --json`).
- **Use when:** prototyping without Open Design MCP (`impeccable-prototype`, see [impeccable-backend.md](impeccable-backend.md)) or auditing any screen's contrast, typography, and layout hierarchy.

### `awesome-design-md` (VoltAgent) — page anatomy & block composition
Breaks common page types (landing, pricing, dashboard, settings, footer, testimonials) into their constituent functional blocks (hero, CTA hierarchy, comparison table, status cards, scroll cadence).
- **Use when:** starting a page type and deciding which structural blocks belong on the screen and in what order.

### `magicui` (`magicuidesign/magicui`) — ready-made interactive accents
64 MIT-licensed interactive components indexed locally in `magicui-components/*.json` (spotlight cards, border beams, marquees, bento grids, animated counters, subtle grid/dot backgrounds).
- **Use when:** a surface feels flat and needs one deliberate interactive accent or structured bento layout.
- **Install rule:** always copy the exact CLI command from the JSON file's `installation` field — never type install URLs from memory.

### `shadcn-ui` (`shadcn-ui/ui`) — foundational UI primitives
Accessible, unstyled/themeable structural components (dialogs, selects, dropdowns, sidebars, command palettes, data tables, calendars, charts).
- **Use when:** the screen needs standard interactive controls, overlays, or navigation chrome styled to `ui-context.md` tokens.

### `animata` (`codse/animata`) — layout & scroll-reveal patterns
Bento grids, card stacks, parallax scroll sections, and progressive text/section reveals.
- **Use when:** vertical scrolling feels static and needs structured spatial rhythm.

### `neobrutalism-components` (`ekmas`) — high-contrast character fallback
Bold borders, crisp offset shadows, and high-contrast geometry.
- **Use when:** a design looks overly generic or timid and the product domain suits an unapologetically bold visual voice.

### `css-button-generator` (`stepura-v-g`) — pure-CSS button treatments
Pure CSS button states, micro-interactions, and focus/hover treatments.
- **Use when:** primary or secondary CTAs lack tactile hierarchy.

## Web Showcases (Browse When Exploring Direction)

| Source | Best for |
| --- | --- |
| `motionsites.ai` | Production motion and transition showcases |
| `freefrontend.com/scroll-trigger-js` | Scroll-triggered reveal patterns |
| `designprompts.dev` | Visual direction prompts and layout concepts |
| `ui.aceternity.com` | Hero and interactive surface accents |
| `getdesign.md/design-md` | Periodic table of page anatomy templates |
| `designmd-store.com` | Reference layout breakdowns |
| MDN CSS Filter Reference | Native CSS filter/backdrop composition |

## Reference Discipline

1. **Adapt patterns, never paste foreign themes.** Translate block order, grid proportions, and motion cues into the project's own hex, font, and radius tokens.
2. **Quality bars still govern.** Every borrowed pattern must pass `antislop*`, `ui-ux-pro-max` (4.5:1 contrast, 44px+ touch targets), and cross-breakpoint consistency.
3. **Traceability is mandatory.** Record every used source and exact block/pattern in `design/NN-<slug>.md` under **References used**; verify after generation (Reference Gate) that the declared pattern actually appears in the resulting artifact.
4. **Read source files when inspecting local repos.** Inspect `.tsx` / `.css` structure rather than guessing from filenames.
