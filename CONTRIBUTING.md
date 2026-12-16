# Contributing to SELCy Skills

SELCy stays reliable because every rule earns its token budget and mechanical checks enforce what prose alone cannot. Follow these rules before opening a pull request.

## Design Rules for Skills

1. **500-line hard ceiling per `SKILL.md`.**
   Keep `SKILL.md` focused on workflow, gates, `Common Rationalizations`, `Red Flags`, and `Verification`. Move deep protocols, checklists, and examples (>100 lines) to 1-level `references/*.md` files loaded only when needed.
2. **Scripts over paragraphs.**
   Whenever a check is deterministic (filesystem state, git branches/commits, secret regexes, manifest sync, CI YAML generation), write a zero-dependency Python stdlib script under `scripts/` and add unit tests in `tools/test_scripts.py` instead of adding more prose.
3. **Rule budget discipline.**
   Before adding a new prohibition or step to an existing `SKILL.md`, check whether an older redundant paragraph can be tightened or moved to `references/`.
4. **English and host portability.**
   Keep all public skill files in consistent English. Never hardcode personal machine paths (absolute server home folders or pinned Playwright Chromium build revisions).
5. **Frontmatter & trigger hygiene.**
   Stick strictly to Agent Skills Spec keys (`name`, `description`, `license`, `allowed-tools`, `metadata`, `compatibility`). Descriptions must state **what the skill does + explicit "Use when/before/after..." trigger vocabulary** without spoiling the full procedure or colliding with sibling skills.

## Required Checks Before Opening a PR

Run all five checks locally — the same five run in [.github/workflows/validate-skills.yml](.github/workflows/validate-skills.yml):

```bash
python tools/validate_skills.py       # Official Agent Skills validator (skills_ref)
python tools/check_refs.py            # All /selcy-* and @selcy-* cross-references resolve
python tools/lint_skills.py           # <=500 lines, YAML safety, references/ links & anchors, portability, anti-drift
python tools/eval_triggers.py --min-rank1 90  # Trigger routing accuracy & description collision check
python tools/test_scripts.py          # Unit tests for runner, verify-gate, milestone-git, security-scan, generate-ci, benchmark_collect
```

## When Adding or Modifying Scripts or Skills

- **Modified a skill's `description:`** → update `tools/trigger_cases.json` if new trigger vocabulary was added and confirm `eval_triggers.py` stays >= 90% Rank-1 with zero collisions.
- **Added or changed a script under `scripts/`** → add deterministic unit tests in `tools/test_scripts.py` covering both happy paths and failure/refusal paths.
- **Changed user-visible workflow, commands, or counts** → update `README.md` and `CHANGELOG.md` in the same PR so anti-drift checks stay green.
