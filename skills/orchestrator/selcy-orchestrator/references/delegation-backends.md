# Delegation Backends, Host Detection, and Progressive Validation

`selcy-orchestrator` runs on **any AI coding agent** (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes). State persistence and worker delegation adapt cleanly to the host while enforcing the exact same mechanical gates (`verify-gate.py`, `wave-plan.py`, `milestone-git.py`, `check-design-artifact.py`, `orch-state.py`).

## 1. Automatic Host & Stage Detection

Before creating state or delegating work, run:

```bash
python3 <skill-dir>/scripts/orch-state.py detect "<project-dir>"
```

The script inspects environment variables, installed CLIs on `PATH`, design tools (`impeccable`), `docs/prd.md`, `context/progress-tracker.md`, `context/ui-context.md`, and `design/` without guessing:

| Detected Environment | State Backend | Delegation Path |
| --- | --- | --- |
| **Claude Code / OpenCode / Antigravity (`agy`) / Codex / Gemini CLI** | `universal-json` (`context/.orchestrator-state.json`) | Native host subagent (inside `../wt-<NN>`) or `../scripts/runner.py` |
| **Orca** (`ORCA_CLI_COMMAND` / `ORCA_TERMINAL_HANDLE` set) | `universal-json` (`context/.orchestrator-state.json`) | Native subagent, **Orca worker agents** (cross-agent fan-out visible in Orca UI), or `../scripts/runner.py` |
| **T3 Code** (desktop/web/mobile control plane wrapping local CLIs) | `universal-json` (`context/.orchestrator-state.json`) | Active thread CLI's native subagent or `../scripts/runner.py` (with approvals surfaced in T3 Code desktop/mobile UI) |
| **Hermes with Kanban enabled** (`HERMES_KANBAN_TASK` / `kanban_*` tools active) | `hermes-kanban` (optional adapter in [hermes-kanban-backend.md](hermes-kanban-backend.md)) | `../scripts/runner.py` (`opencode`, `claude`, `agy`, `codex`, `gemini`) driven by the 60-second gateway dispatcher |

Present the detected host, state backend, installed runners, and current pipeline stage to the engineer **once** at startup and persist the confirmed choices with `../scripts/orch-state.py init`.

## 2. Delegation Modes (Same Pointer-Only Contract)

Whichever delegation mode the host uses, **four invariants never relax**:
1. **Worktree isolation:** every feature build executes in its own worktree (`../wt-<NN>` on `feat/<NN>-<slug>`) created by `../scripts/milestone-git.py feature-worktree`.
2. **Pointer-only prompt:** send only the worktree path and the skill invocation (`/selcy-implement <NN>`, `/selcy-debug`, `/selcy-check review milestone <slug>`, or `/selcy-test <NN>`) — never paraphrase the spec or bypass `@selcy-implement`'s input-coverage gate.
3. **Distinct review model:** `/selcy-check review` always runs in a **fresh context on a model different from `build:`** (verified mechanically via `Reviewer-Model:` against `## Models` in `verify-gate.py`). Never hardcode literal model IDs inside wrapper agent prompts (such as OpenCode `selcy.md`); read the active reviewer session/config's exact model ID dynamically.
4. **Zero-token gate verification:** exit `0` from any subagent or CLI worker is only a claim until `verify-gate.py --mode post-build` passes.

### Mode A: Native Host Subagents (Fastest In-Session)
Use when the active host exposes a subagent tool (Claude Code `Agent`, Antigravity `invoke_subagent`, OpenCode subagent):
- Spawn one scoped role subagent (`selcy-builder`, `selcy-designer`, `selcy-reviewer`) per task in the wave (up to `concurrency`), pinned to `../wt-<NN>` for builders.
- **Never bypass role subagents with an unscoped generic host subagent** (such as OpenCode `general`) on transient `503` / rate-limit errors: generic subagents lack `*.env*` secret-read denials, skill scoping, and read-only review locks. Retry the scoped role subagent with bounded backoff (max 2 retries) or block cleanly via `B4` and report the provider outage.
- **Never spawn a fresh `selcy-builder` subagent just to edit 2 post-merge lines in `context/progress-tracker.md`:** reconcile lightweight post-merge state directly on `milestone/<slug>` before `orch-state.py update`.
- Record the subagent/conversation ID via `../scripts/orch-state.py update "<project-dir>" --feature <NN> --session-id <id>` so interrupted runs can resume the same worker.
- For `/selcy-check review`, spawn a fresh `selcy-reviewer` subagent pinned to a different model — if the host's native subagent cannot switch models, fall through to Mode B (`../scripts/runner.py`) or Mode C (Orca cross-agent worker) rather than running a same-model review.

### Mode B: CLI Runner (`../scripts/runner.py` — Universal Cross-Agent / Cross-Model)
Use when delegating across different CLIs or models (`opencode`, `claude`, `agy`, `codex`, `gemini`), when the host has no native subagent tool, or under Hermes autopilot. See [runners.md](runners.md) for the live capability matrix, flags, and Windows timeout cleanup.
- **Per-lens fan-out for milestone reviews:** headless CLI reviewers do not always fan out native subagents reliably; on multi-feature milestone diffs, run **four focused `runner.py` lens calls** (`Standards`, `Spec`, `Security`, `Tests`) in parallel or sequentially using `selcy-check/references/review-personas.md`, followed by one short aggregator/probe pass writing `context/.reviews/milestone-<slug>.md` (avoiding single-session `rc=124` timeouts and multi-million cache-token churn).

### Mode C: Host Control-Plane Workers (Orca & T3 Code)
- **Orca:** when running inside Orca and the engineer wants cross-agent orchestration (e.g., Claude Code building features while Codex reviews) or live worktree cards in Orca's UI, dispatch workers through Orca's orchestration layer while still enforcing `wave-plan.py`, `verify-gate.py`, and `milestone-git.py`.
- **T3 Code:** T3 Code wraps local CLIs (`claude`, `codex`, `opencode`, `agy`, etc.). Run Mode A (native subagent of the active thread CLI) or Mode B (`../scripts/runner.py`) inside the thread, and pause at every human checkpoint (PRD, SDD, design approval, owed decisions, PR merge, optional deploy) so approvals work cleanly from desktop or mobile.

## 3. Mandatory Progressive Validation Packet (After Every Feature or Wave)

Never close a feature or wave with only a dry status line ("feature 01 done"). After `milestone-git.py merge-feature` passes, deliver a **Progressive Validation Packet** automatically (without waiting for the engineer to ask):

1. **Progress map & mechanical proof:**
   - Current milestone progress (e.g. `Milestone m1 — 2/5 features done: 00 done, 01 done, 02a next`), test pass count, and `verify-gate.py` result (`ok: true`).
2. **Verified live preview URL & port:**
   - Run `python3 <skill-dir>/scripts/orch-state.py probe-preview --url "<preview-url>"` first, and persist the URL right after the first passing probe with `python3 <skill-dir>/scripts/orch-state.py update "<project-dir>" --preview-url "<preview-url>"`. If it fails, restart the preview server and re-probe; never report an unprobed or dead URL.
3. **Ready-to-use local dev credentials:**
   - Provide the local dev seed `email` and `password` (never production secrets) whenever an auth surface exists, or state plainly: *"No login required yet — auth is introduced in feature NN."*
4. **"What to look for and try" (2–4 plain-language steps):**
   - Translate `## Check When Done` into concrete actions with direct routes (e.g., *"1. Open `http://localhost:3001/dispatch` and sign in as `demo@local / demo1234`. 2. Click row #1 to open the detail drawer. 3. Update status and refresh to confirm persistence."*).
5. **Side-by-side Prototype vs Live visual evidence (for UI features):**
   - Run `check-design-artifact.py "<project-dir>" --feature <NN> --verify-live-css <ui-src-dir>` to verify live CSS/markup token parity against the approved prototype.
   - Capture live desktop (`1360x900`) and mobile (`390x844`) PNGs (`design/<NN>-<slug>-live-desktop.png`, `design/<NN>-<slug>-live-mobile.png`) and list them alongside the prototype PNGs (`design/<NN>-<slug>-desktop.png`, `design/<NN>-<slug>-mobile.png`) — or render them inline when the host supports chat visuals — so the engineer can verify visual fidelity in seconds.
