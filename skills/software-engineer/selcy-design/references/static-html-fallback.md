# Static HTML Prototype Fallback (`static-html-fallback`)

Use this mode **only** when Open Design MCP is not installed or unavailable **and** the engineer explicitly approves `design backend: static-html-fallback` in `context/ui-context.md`. Never enter this mode silently when Open Design MCP temporarily fails — ask first.

The goal is keeping the exact same visual contract (`design/NN-<slug>-ref.html`, PNG screenshots, and `design/NN-<slug>.md`) for teams without Open Design MCP, while keeping the degraded backend 100% visible to `/selcy-implement` and `/selcy-check`.

## Rules That Stay Mandatory

1. **Design tokens come strictly from `context/ui-context.md`.**
   Define CSS custom properties (`:root { --bg: ...; --surface: ...; --text: ...; --primary: ...; --radius: ...; }`) matching the exact hex colors, font families, spacing scale, and radii in `context/ui-context.md`. Do not pull default Tailwind/Bootstrap themes or unratified indigo/violet palettes.
2. **Self-contained static HTML with explicit responsive breakpoints.**
   Write `design/NN-<slug>-ref.html` with inline `<style>` and `@media` rules covering every breakpoint named in `## Design Reference` (`1360px` desktop, `390px` mobile, and `820px` tablet when requested). Zero build step, zero framework CDN required, zero live API calls or `alert()`/`prompt()`/`confirm()`.
3. **Reference Pattern Gate & Anti-Slop Gate still run in full.**
   Pre-declare at least one concrete pattern from [design-inspiration.md](design-inspiration.md) or [magicui-components/README.md](magicui-components/README.md), verify it appears in the authored HTML, and run the mechanical Post-Run Anti-Slop grep (no `alert(`, no emoji UI icons, no default AI purple/indigo unless ratified, no `Lorem ipsum` / `John Doe`, no generic `Click here` / bare `Submit` CTAs).
4. **Render real PNG screenshots at every requested breakpoint.**
   Use headless Chromium via [link-design-artifact.py](../scripts/link-design-artifact.py) (or copy-and-screenshot from a staging file) to capture `design/NN-<slug>.png` (desktop + mobile when requested) and verify there is no horizontal overflow at `390px`. If headless Chromium is not available on the host, state **"screenshots skipped: no headless Chromium on host — open `design/NN-<slug>-ref.html` in a browser for visual approval"** in `design/NN-<slug>.md`; never pretend screenshots exist.
5. **Label the backend transparently in `design/NN-<slug>.md`.**
   Record `design backend: static-html-fallback (no Open Design MCP)` at the top of `design/NN-<slug>.md`, fill all required fields (frame index, tokens used, cross-breakpoint decisions, ready-made components, references used, undrawn states, artifact locations), and append `_feature NN designed (static-html-fallback), artifacts at design/NN-<slug>.md + design/NN-<slug>-ref.html_` under `## Design` in `context/progress-tracker.md`.
6. **Human approval gate before build.**
   Just like Open Design runs, hand the HTML path and PNG screenshots to the engineer for approval before `/selcy-implement NN` starts. Downstream `/selcy-implement`, `/selcy-check`, and `verify-gate.py` read the exact same files with no special-casing needed.
