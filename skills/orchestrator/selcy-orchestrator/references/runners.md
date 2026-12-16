# Runners: delegating to Claude Code, Codex, Antigravity, or opencode

[runner.py](../scripts/runner.py) is the only place a CLI line is built. The orchestrator passes a skill name and arguments; the adapter renders the invocation, runs the CLI in `<project-dir>`, and returns one JSON object: `ok`, `exit_code`, `argv`, `prompt`, `session_id`, `session_id_source`, `result`, `cost_usd`, `stderr_tail`.

```bash
python3 <skill-dir>/scripts/runner.py claude spawn --project-dir "<dir>" \
  --skill selcy-implement --args 04 --title inv-04-login --model <model>
python3 <skill-dir>/scripts/runner.py claude resume --project-dir "<dir>" \
  --session <id> --skill selcy-debug
python3 <skill-dir>/scripts/runner.py codex spawn --project-dir "<dir>" --skill selcy-check --args "review 04" --dry-run
```

`--dry-run` prints the argv without executing; use it to inspect what an adapter will do.

## Capability matrix

| | `opencode` | `claude` | `codex` | `agy` |
|---|---|---|---|---|
| Skill prefix in prompt | `@` | `/` | `$` | `/` |
| Session title | `--title` | `--name` | not supported | not supported |
| Session id source | parsed `ses_…` or `session list` by title | JSON `session_id` | JSONL `thread.started` | best-effort key search in JSON |
| Resume | `--session` | `--resume` | `exec resume <id>` | `--conversation` |
| Cost in output | no (use `session-cost.py`) | `total_cost_usd` | token events only | unknown |
| Permission level | `--auto` | `acceptEdits` + tool allowlist | `--sandbox workspace-write` | `--mode accept-edits` |
| Verified on a real run | CLI flags checked with `--help` | **yes, live probe** (spawn + id extraction) | flags from public docs only | flags checked with `--help`; output shape unverified |

Only `claude` has been run end to end. Treat the other three as **unproven until the delegation probe (Prerequisite 5) passes on your machine**. The probe is the contract; this table is not.

## What a weaker adapter costs you

- **No title** (`codex`, `agy`): the session-drift check (B0) cannot find a build session by title. Rely on the card comment, which stores the id the moment the run starts, and on `git log` for the feature's commits.
- **Unknown session id**: if `session_id` is null after a run, do not invent one and do not resume with `--continue` (it picks the most recent session in the directory, which may belong to another feature). Re-run the stage from its start; the build is safe to restart because `verify-gate.py` checks the tree, not the session.
- **No cost field**: the cost report is incomplete. Say so in the completion report.

## Permissions are the engineer's decision

The presets are the narrowest that let a builder run tests and commit. They are not sandboxes against a hostile repo. Tighten or loosen them by editing `build_argv` in `runner.py`, deliberately, per project. The orchestrator never adds `--dangerously-skip-permissions` or an equivalent on its own.

## Skill invocation in headless mode

Each CLI must resolve `/selcy-implement 04` (or `@`, `$`) as a skill, not as plain text. Claude Code runs user-invoked skills when the `-p` prompt begins with the skill name; confirm once per machine with a read-only skill (`--skill selcy-sync`) and read the answer. If a CLI treats it as plain text, the builder never loaded the skill's gates; stop and report rather than proceeding.

## Adding an adapter

Add the prefix to `SKILL_PREFIX`, a branch in `build_argv`, and a branch in `extract`. Keep the JSON shape. Run `--dry-run` for spawn and resume, then one real probe.
