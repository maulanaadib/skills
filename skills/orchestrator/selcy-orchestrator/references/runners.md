# Runners: delegating to Claude Code, OpenCode, Antigravity, Codex, or Gemini CLI

[runner.py](../scripts/runner.py) is the only place a CLI line is built. The orchestrator passes a skill name and arguments; the adapter renders the invocation, closes `stdin` (so CLIs like `opencode` never hang waiting on piped input), runs the CLI in `<project-dir>`, and returns one JSON object: `ok`, `exit_code`, `argv`, `prompt`, `session_id`, `session_id_source`, `result`, `cost_usd`, `usage`, `stderr_tail`.

```bash
python3 <skill-dir>/scripts/runner.py claude spawn --project-dir "<dir>" \
  --skill selcy-implement --args 04 --title inv-04-login --model <model>
python3 <skill-dir>/scripts/runner.py agy resume --project-dir "<dir>" \
  --session <conversation_id> --skill selcy-debug
python3 <skill-dir>/scripts/runner.py opencode spawn --project-dir "<dir>" \
  --skill selcy-check --args "review 04" --title inv-04-review
python3 <skill-dir>/scripts/runner.py codex spawn --project-dir "<dir>" \
  --skill selcy-implement --args 04 --dry-run
```

`--dry-run` prints the argv without executing; use it to inspect what an adapter will do.

## Capability matrix

| | `opencode` | `claude` | `agy` | `codex` | `gemini` |
|---|---|---|---|---|---|
| Skill prefix in prompt | `@` | `/` | `/` | `$` | `/` |
| Session title | `--title` | `--name` | not supported | not supported | not supported |
| Session id source | NDJSON `sessionID` (fallback `session list`) | JSON `session_id` | JSON `conversation_id` | NDJSON `thread.started` | JSON `session_id` (best effort) |
| Resume | `--session` | `--resume` | `--conversation` | `exec resume <id>` | `--resume` |
| Cost / token telemetry | `cost` + `tokens` from `step_finish` (or `session-cost.py`) | `total_cost_usd` + `usage` | `usage` tokens (no USD cost) | `turn.completed` `usage` | `stats` tokens (no USD cost) |
| Permission level | `--auto` | `acceptEdits` + tool allowlist | `--mode accept-edits` | `--sandbox workspace-write` | `--approval-mode auto_edit` |
| Verified on a real run | **yes, live probe** (spawn + resume + NDJSON parse) | **yes, live probe** (spawn + id + cost) | **yes, live probe** (spawn + resume + id + usage) | flags from public docs only | flags from public docs only |

Treat `codex` and `gemini` as **unproven until the delegation probe (Prerequisite 5) passes on your machine**. Even for verified adapters, run Prerequisite 5 once per project so auth, model names, and skill resolution are confirmed on the live machine.

## What a weaker adapter costs you

- **No title** (`agy`, `codex`, `gemini`): the session-drift check (B0) cannot find a build session by title. Rely on the card comment, which stores `session_id` the moment the run finishes or starts, and on `git log` for the feature's commits.
- **Unknown session id**: if `session_id` is null after a run, do not invent one and do not resume with `--continue` (it picks the most recent session in the directory, which may belong to another feature). Re-run the stage from its start; the build is safe to restart because `verify-gate.py` checks the tree, not the session.
- **Monolithic CLI review timeout (`rc=124`)**: if a single headless `runner.py` invocation for `/selcy-check review milestone <slug>` times out (`rc=124`) or balloons cache reads, do **not** retry the same monolithic prompt. Fan out four focused per-lens `runner.py` calls (`Standards`, `Spec`, `Security`, `Tests`) scoped to the production diff (`':!test/**' ':!tests/**' ':!context/**'`) plus one short aggregator/probe pass that verifies `blocks-close` claims and writes `context/.reviews/milestone-<slug>.md`.
- **No USD cost field** (`agy`, `codex`, `gemini`, or custom `opencode` providers reporting `cost: 0`): report token counts from `usage` and note that USD cost is unavailable.

## Permissions are the engineer's decision

The presets are the narrowest that let a builder run tests and commit. They are not sandboxes against a hostile repo. Tighten or loosen them by editing `build_argv` in [runner.py](../scripts/runner.py), deliberately, per project. The orchestrator never adds `--dangerously-skip-permissions` or an equivalent on its own.

## Skill invocation in headless mode

Each CLI must resolve `/selcy-implement 04` (or `@`, `$`) as a skill, not as plain text. Confirm once per machine with a read-only skill (`--skill selcy-sync`) and read the answer. If a CLI treats it as plain text, the builder never loaded the skill's gates; stop and report rather than proceeding.

## Adding an adapter

Add the prefix to `SKILL_PREFIX`, a branch in `build_argv`, and a branch in `extract`. Add a fixture test in `tools/test_scripts.py`, run `--dry-run` for spawn and resume, then one live probe.
