# Magic UI Components — Local Reference Index

64 MIT-licensed components from Magic UI (`magicui.design`), stored as JSON specifications in this directory. Used by `selcy-design` to pick implementable interactive components and record their exact installation commands under **Ready-made components** in `design/NN-<slug>.md`.

## JSON Schema

Each component file carries:

```json
{
  "name": "MagicCard",
  "type": "card",
  "description": "A spotlight effect that follows your mouse cursor...",
  "metadata": { "title": "Magic Card", "author": "dillionverma" },
  "installation": {
    "pnpm": "pnpm dlx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "npm": "npx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "yarn": "yarn dlx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "bun": "bunx --bun shadcn@latest add \"https://magicui.design/r/magic-card\""
  },
  "props": [],
  "usage": "..."
}
```

**Rule:** `installation` holds the official `shadcn` CLI command (`https://magicui.design/r/<file-slug>`). Always copy the command verbatim from the JSON file matching the project's package manager — never reconstruct install commands from memory.

## Catalog by JSON `type` Field (64 Files)

The list below reflects the literal `type` field verified across all 64 JSON files (`type` is occasionally loose functionally — e.g. `confetti` and `file-tree` carry `"type": "button"`, and `animated-beam` carries `"type": "input"` — so always read `description` and `usage` before choosing a component):

- **component** (50): `android`, `animated-circular-progress-bar`, `animated-gradient-text`, `animated-grid-pattern`, `animated-list`, `animated-shiny-text`, `aurora-text`, `avatar-circles`, `bento-grid`, `blur-fade`, `border-beam`, `box-reveal`, `code-comparison`, `cool-mode`, `dock`, `dot-pattern`, `flickering-grid`, `flip-text`, `globe`, `grid-pattern`, `hero-video-dialog`, `hyper-text`, `icon-cloud`, `interactive-grid-pattern`, `iphone-15-pro`, `lens`, `line-shadow-text`, `marquee`, `meteors`, `morphing-text`, `number-ticker`, `orbiting-circles`, `particles`, `pointer`, `retro-grid`, `ripple`, `safari`, `scratch-to-reveal`, `script-copy-btn`, `scroll-based-velocity`, `scroll-progress`, `shine-border`, `sparkles-text`, `spinning-text`, `terminal`, `text-animate`, `text-reveal`, `typing-animation`, `warp-background`, `word-rotate`
- **button** (10): `animated-subscribe-button`, `confetti`, `file-tree`, `glow-button`, `interactive-hover-button`, `pulsating-button`, `rainbow-button`, `ripple-button`, `shimmer-button`, `shiny-button`
- **card** (3): `magic-card`, `neon-gradient-card`, `tweet-card`
- **input** (1): `animated-beam`

## When to Use

- When a screen calls for a structured layout or motion accent covered by an existing component (such as `bento-grid`, `marquee`, `number-ticker`, or `magic-card`), name it in `design/NN-<slug>.md` with its exact `installation` command so `/selcy-implement` installs the tested component instead of reinventing it from scratch.
