# Optional Backend: Hermes Kanban & 60-Second Gateway Dispatcher

Use this adapter **only** when `../scripts/orch-state.py detect` reports `hermes_kanban_active: true` (i.e. `HERMES_KANBAN_TASK` / `HERMES_KANBAN_WORKSPACE` or the `kanban_*` toolset is enabled on the active Hermes profile) and the engineer wants background 60-second autopilot ticks.

On every other AI agent (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI, Orca, T3 Code, or Hermes without kanban enabled), ignore this file completely and use the universal default state (`context/.orchestrator-state.json` via `../scripts/orch-state.py`).

## Prerequisites (Hermes Autopilot Only)

1. Enable the kanban toolset on the active Hermes profile (`hermes tools enable kanban`). Whichever profile invokes `/selcy-orchestrator` is the worker profile the dispatcher spawns.
2. Confirm the gateway dispatcher is running (`hermes gateway status`). On Linux, enable user lingering once (`sudo loginctl enable-linger <user>`) so background workers outlive dispatcher ticks.

## Mapping Universal State to Hermes Kanban

Keep `context/.orchestrator-state.json` synchronized with the kanban board so both `selcy-orchestrator-ops` and non-Hermes sessions can inspect the same truth:

| Universal Lifecycle Action | Hermes Kanban Call |
| --- | --- |
| Initialize pending features (Phase A1) | `kanban_create(title="Build <NN>: <feature name>", assignee="selcy-orchestrator", body="<pointer to context/feature-specs/NN-*.md>", parents=[<dep-card-ids>])` — check `kanban_list` first for idempotency; zero-padded two-digit `NN` always. |
| Start worker tick (Phase B0) | Read `HERMES_KANBAN_TASK` / `HERMES_KANBAN_WORKSPACE`, then call `kanban_show()` to inspect body, parent handoffs, and comment thread. |
| Record build / review / test session ID (Phase B1 / B3) | Immediately call `kanban_comment(text="build session: <id> — <prefix>-<NN>-<slug>")` and save in card metadata **before** waiting on the runner. |
| Keep long builds alive (Phase B1) | Call `kanban_heartbeat(note="delegated <NN> via runner.py, waiting")` at least hourly while waiting synchronously. |
| Hold card for design approval (Gate 2) | Comment `"waiting for design approval on feature <NN>"` and hold the card until the engineer explicitly approves and `orch-state.py approve-design --feature <NN>` runs. |
| Close verified card (Phase B3c) | Call `kanban_complete(summary=..., metadata=...)` **and** send the full Progressive Validation Packet reply on the active chat gateway (`Telegram`, `Discord`, or active chat). |
| Block on owed decision / failure (Phase B4) | Call `kanban_block(reason="...")`, send the full block report verbatim to the chat gateway, and include the exact resume command (`hermes kanban unblock <card-id>`). |

## Phase A Exit Rule (Hermes Mode Only)

After creating cards, recording project settings (`runner:`, `build:`, `review:`, `test:`, `concurrency`, preview port, dev seed credentials), and disclosing any inert parallel controls on serial DAGs, **exit Phase A without working any card** so the 60-second gateway dispatcher claims the first `ready` card cleanly.
