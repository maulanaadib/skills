# Open Design — Empirically Verified Gotchas

Read on demand when operating the Open Design MCP backend ([open-design-backend.md](open-design-backend.md)). Each item documents a failure paid for in real runs, how to recognize it, and the verified fix.

## 1. `od export --format image/pdf` only works in the desktop runtime

`od export <file> --project <id> --format image --out <path>` exists in the daemon CLI and looks like an official PNG export path. On a headless server (or whenever the Electron desktop renderer is not running), it fails with:

```text
UPSTREAM_UNAVAILABLE: desktop renderer unavailable: connect ENOENT <path>
```

Image, PDF, and PPTX export talk to the Electron desktop renderer over `/tmp/open-design/ipc/<namespace>/desktop.sock`. Headless hosts lack that socket.

**Verified path:** render the physical HTML artifact with headless Chromium via `../scripts/link-design-artifact.py --screenshot design/NN-<slug>.png` (which auto-discovers Playwright Chromium or system Chromium without Xvfb/Electron overhead).

## 2. `strategyTask.route: "full_plan"` is a policy label, not a 2-run promise

Verified on `od-next-strategy` v3.3.8: single-run completions that produce an artifact immediately still report `route: "full_plan"` with `artifactCount: 1`, `deliverableValid: true`, `inputStage: "request"`, `display.runIds` containing **one** run, `settlementReason: "ended"`, and `executionIntent: "produce"`. Treating `route: "full_plan"` alone as "wait for a second run" stalls forever on a second run that never spawns.

**True 2-run signature:** `display.runIds` has length **`> 1`**, `display.currentRunId` moves to a new `runId` (`inputStage: "production"`), and the first run ended with `artifactCount: 0` + `deliverableValidation: "no_artifact"`. Poll the new `runId` until terminal — do **not** call `start_run` again while `currentRunId` is active.

**External MCP client caveat (`clientType: "external_mcp"`):** when calling `mcp__open_design__*` from an external agent host (such as Hermes), the planning run sometimes terminates at `artifactCount: 0` with `display.runIds` still length 1 because no IDE host drives the follow-up turn. If that happens, call `start_run` once more on the same project (prompt cache stays warm) with an explicit single-turn production directive: *"This is a direct production command, not a planning request — write the HTML artifact in this run and do not stop at a planning marker."* Cap retries at 2; after 2 empty runs, fix the prompt rather than restarting the daemon.

## 3. Polling: `status: "running"` with static file mtime is not a hang

Poll `get_run` every 30–60 seconds. Unchanged artifact file size during the first several minutes means the inner agent is generating layout/CSS in memory, not hung. Confirm liveness by checking that `<OD_DATA_DIR>/runs/<runId>/events.jsonl` is growing. Official run duration is 5–30 minutes; `cancel_run` out of impatience discards valid in-progress work.

## 4. `get_vela_login_status` plan/balance is daemon auth, not inference billing

`plan: free` or `balanceUsd: 0` in `get_vela_login_status` does **not** mean Open Design will fail on large runs. Daemon login authenticates the daemon; model inference bills through `agentModels.<agentId>.model` in `<OD_DATA_DIR>/app-config.json` (`default` uses the engineer's local CLI subscription; `custom:...` routes to the engineer's own endpoint). Report plan/balance only if a paid cloud model is unexpectedly active.

## 5. Legacy MCP tool names vs the 22 real tools

Verified against Windows (daemon 0.27.3) and Linux daemons — Open Design exposes exactly 22 MCP tools:
`list_projects`, `get_project`, `create_project`, `delete_project`, `list_files`, `get_file`, `get_artifact`, `create_artifact`, `write_file`, `delete_file`, `search_files`, `get_active_context`, `list_skills`, `list_plugins`, `list_agents`, `collect_brief`, `confirm_brief`, `start_run`, `get_run`, `cancel_run`, `get_vela_login_status`, `start_vela_login`.

Never call removed legacy names (`register_open_design_artifact`, `prepare_open_design_brief`, `check_open_design_artifact`, `export_open_design_artifact`, `create_open_design_design_system`, `set_active_design_system`, `list_open_design_skills`), and never look for `collectionId` (use `projectId`).

## 6. `.od-frames/` holds empty device shells, not generated previews

The `.od-frames/` directory inside an Open Design project contains blank frame wrappers (`android.html`, `iphone.html`, `neutral.html`, `layout.css`), never rendered screenshots of your screen. Always generate screenshots from the resolved HTML artifact via `../scripts/link-design-artifact.py --screenshot`.

## 7. `AGENT_AUTH_REQUIRED` when the daemon's default CLI is unauthenticated

When `get_run` returns `status: "failed"`, `errorCode: "AGENT_AUTH_REQUIRED"`, and `retryable: false` (e.g. `agentId: "claude"` reporting *"Not logged in"*), rewriting the prompt will not help. Retry `start_run` once with `agent: "<another-entry-from-list_agents>"` (such as `"opencode"`), which overrides `app-config.json` for that run. If the second CLI also fails auth, stop and ask the engineer to authenticate their local CLI.

## 8. `get_artifact` requires `entry:`; `entry_missing` on multi-screen projects is normal

1. Open Design does not populate `metadata.entryFile` for agent-written multi-screen projects (`get_project` returns `entryFile: null`). Calling `get_artifact(project: "<projectId>")` without `entry:` fails with *"no entry file"*. Always pass `entry: "<get_run.artifactPaths[0]>"`.
2. On the second and subsequent screens in the same project, a successful run often reports `status: "succeeded"` alongside `deliverableValid: false` and `deliverableValidation: "entry_missing"`. Judge success by `status: "succeeded"` + non-empty `artifactPaths` + file existence in `resolvedDir`, then proceed to Step C5.
