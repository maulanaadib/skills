# Open Design MCP Backend Protocol

Both supported host environments — **Backend B** (Windows / desktop MCP host in VS Code or OpenCode) and **Backend C** (Linux or macOS daemon with MCP connected) — expose the **exact same 22 Open Design MCP tools**. Steps C0–C5 below govern both; host-specific differences are isolated at the end.

> **Core rule: the Open Design internal agent writes the HTML, never you.** You are the MCP operator, not an HTML author. Never substitute `write_file` or `create_artifact` to hand-write a screen mockup, because doing so bypasses the Open Design generation pipeline. When an output misses a requirement, iterate with a new `start_run` prompt pointing at the exact discrepancy.

## Step C0: Verify MCP connection, daemon liveness, and billing flow

1. Call `list_projects` (`mcp__open_design__list_projects`).
   - **Responds within seconds** → daemon is alive; proceed.
   - **Hangs or times out (common on Windows, Backend B)** → `od mcp` (`daemon-cli.mjs`) is a thin proxy to the Open Design HTTP daemon on port `7456` (`OD_DAEMON_URL`). Opening the Open Design desktop app does **not** automatically start that HTTP daemon, so MCP calls hang without an error message. Do not spawn the daemon silently; give the engineer the one-line start command using the `daemon-cli.mjs --no-open` path configured in their MCP client settings (`claude mcp list` or the host's MCP config — never hardcode a versioned AppData path). Wait for `[od] listening on http://127.0.0.1:7456`, then re-test `list_projects`.
   - **Fails or remains unreachable** → stop immediately. Never fall back to `pen.dev` (retired) and never fabricate `design/NN-*.md`.
2. Call `get_vela_login_status` — `loggedIn: true` is required for daemon authentication.
   - **Auth vs inference billing:** `plan: free` or `balanceUsd: 0` on `get_vela_login_status` is **not** a failure signal on self-hosted or BYOK setups. Daemon login authenticates the daemon; inference follows `agentModels.<agentId>.model` in `<OD_DATA_DIR>/app-config.json` (`default` uses the engineer's local CLI credentials; custom endpoints route to the engineer's own provider). Flag plan/balance only when a paid cloud model is active unexpectedly.
3. Call `list_agents` to confirm which local agent CLIs (`claude`, `opencode`, `copilot`, `byok-*`) the daemon sees on `PATH`. Record connection findings in `design/00-kickoff.md`.

## Step C1: Create one Open Design project per SELCy project

One SELCy project maps to **one** Open Design `projectId` — never create a separate Open Design project per screen, and never look for a `collectionId` (legacy name, does not exist).

```text
create_project(name: "<project-slug>")  ->  projectId (e.g. "my-dashboard-a1b2c3")
```

- Use the stable project slug from `context/project-overview.md`.
- Record `open-design project id: <projectId>` in **both** `context/ui-context.md` and `design/00-kickoff.md`. Every subsequent feature appends screens to this `projectId`.

## Step C2: Choose `skillId` for the screen

Call `list_skills`:

- **Non-empty list:** pick a matching skill whose entry does **not** have `stub: true`:
  - App screens / dashboards: `frontend-design`, `web-artifacts-builder`, `artifacts-builder`
  - Public landing pages: `frontend-design`, `frontend-dev`
  - Minimal / editorial surfaces: `minimalist-ui`
  - Mobile auth / login flows: `login-flow`
  - Heavy data visualization: `d3-visualization`, `data-report`
  - Existing UI clone: `web-clone`
- **Empty list (`skills: []`, common on Windows installs):** not an error. Proceed without passing `skill` to `start_run`; the daemon uses its built-in default.
- **`designSystemRequired: true` is a soft hint, not a blocker:** empirically verified that `start_run(skill: "frontend-design")` succeeds when `designSystemId` is `null` and follows explicit prompt tokens.

## Step C3: Design-system bridge (explicit prompt tokens win)

`context/ui-context.md` is the one-way source of truth (`ui-context.md` → Open Design, never reverse).

- `list_plugins` lists catalog plugins (including `design-system-*` entries with `id`, `title`, and visual `description`). There is **no** `list_resources`, `read_resource`, `create_open_design_design_system`, or `set_active_design_system` tool.
- Some daemon releases (verified on 0.27.3) reject `create_project(designSystem: "<slug>")` with `DESIGN_SYSTEM_NOT_FOUND` even for slugs listed in `list_plugins`, and attaching a catalog slug overrides `ui-context.md` tokens.
- **Verified primary path:** call `create_project` without `designSystem` (`designSystemId: null`) and pass the exact hex colors, font families, spacing, and border-radius tokens from `context/ui-context.md` explicitly in every `start_run` prompt. Only attach a catalog `designSystem` slug if the engineer chooses it at kickoff and it passes a live `create_project` test on their daemon.

## Step C4: Run one `start_run` per screen and breakpoint

For each screen (and a separate run for mobile `390px` or tablet `820px` when requested by `## Design Reference`):

1. **Launch:** call `start_run(project: "<projectId>", prompt: "...", [skill: "<skillId>"])` **without** `agent:` so the daemon uses the engineer's configured default.
   - Include in `prompt`: screen purpose and role, viewport width (`1360`, `390`, or `820`), block-by-block content, exact tokens from `context/ui-context.md`, declared reference pattern (`repo + block/pattern`), consistency instruction (*"This screen belongs to feature NN of `<product>` — keep navigation shell and tokens consistent with existing screens in this Open Design project"*), and **verbatim anti-slop rules** (no `alert()`/`prompt()`/`confirm()`, no emoji as UI icons, no default indigo/violet palette unless specified in `ui-context.md`, no `Lorem ipsum` / `John Doe` placeholders, product-verb microcopy instead of `Click here` / generic `Submit`).
2. **Handle `AGENT_AUTH_REQUIRED` immediately:** if `get_run` fails with `errorCode: "AGENT_AUTH_REQUIRED"` (`retryable: false`), the daemon's default CLI lacks auth on this host. Retry `start_run` once with `agent: "<healthy-entry-from-list_agents>"` (for example `"opencode"`), a fresh `requestId`, and the same prompt. If the second agent also fails auth, stop and report the host CLI auth issue to the engineer — never loop to a third agent.
3. **Poll `get_run(runId)` every 30–60 seconds with a hard `503` / gateway circuit-breaker.** Healthy runs legitimately take 5–20 minutes; unchanged file mtimes during early minutes mean the inner agent is reasoning (check `<OD_DATA_DIR>/runs/<runId>/events.jsonl` growth if needed). Never `cancel_run` out of impatience while events are advancing, **but never `sleep` for 30–90+ minutes on dead or `503` gateway loops**:
   - **Circuit-breaker (max 2 retries / 6 minutes total wait on `503` or stalled gateway errors):** if `start_run` or `get_run` returns HTTP `503` / transient gateway errors across 2 spaced retries (~6 minutes total), stop sleeping immediately. If substantive HTML artifacts for this screen are already complete in `resolvedDir` and only a micro-fix round was blocked, link and gate the completed artifacts and disclose the infrastructure-blocked micro-fix round in `design/NN-<slug>.md`. Otherwise, stop immediately and present the engineer (or orchestrator) an explicit switch to `impeccable-prototype` (or `static-html-fallback`) rather than burning hours in `sleep` loops.
   - **Never debug or patch Open Design daemon internals:** do not read Open Design daemon source code (`apps/daemon/src/**`), probe internal routes, or copy raw snapshots manually out of `.file-versions/` to force a broken run through. If balance (`AMR_INSUFFICIENT_BALANCE`), auth, or `503` errors persist after the circuit-breaker trips, switch design backend or block cleanly via `B4`.
4. **Recognize terminal states accurately:**
   - **`strategyTask.route: "full_plan"` is a policy label, not a guaranteed 2-run chain.** A single-run completion routinely carries `route: "full_plan"` alongside `display.runIds` of length 1 and `artifactPaths` populated. A real 2-run chain occurs **only** when `display.runIds` has length `> 1` and `display.currentRunId` advances to a second `runId` after a zero-artifact planning run — follow and poll that new `runId` instead of calling `start_run` again (see [open-design-known-gotchas.md](open-design-known-gotchas.md) #2 for external MCP clients where the production turn must be triggered explicitly).
   - **Multi-screen `entry_missing` is normal:** on the second and later screens in a project, `get_project` has `entryFile: null`, so `get_run` may return `status: "succeeded"` with `deliverableValid: false` and `deliverableValidation: "entry_missing"`. Success is defined by `status: "succeeded"` + `artifactPaths` non-empty + the file present in `resolvedDir`.
   - **`get_artifact` always requires explicit `entry:`** taken from `get_run.artifactPaths[0]`:
     `get_artifact(project: "<projectId>", entry: "<artifactPaths[0]>")`.

## Step C5: Link into `design/` and capture PNG screenshots

Downstream skills (`/selcy-implement`, `/selcy-check`) read `design/NN-<slug>-ref.html` and `design/NN-<slug>.png`. Open Design MCP has no server-safe PNG export tool (`od export --format image` requires a desktop Electron socket). After each run succeeds:

1. Call `get_project(project: "<projectId>")` to obtain `resolvedDir` (`<OD_DATA_DIR>/projects/<projectId>`).
2. Run the bundled helper script to link the HTML artifact and capture the headless Chromium PNG at the spec's viewport width:

```bash
python3 <skill-dir>/scripts/link-design-artifact.py \
  --project-dir "<project-dir>" \
  --resolved-dir "<resolvedDir-from-get_project>" \
  --artifact "<artifactPaths[0]-from-get_run>" \
  --link-name "NN-<slug>-ref.html" \
  --screenshot "design/NN-<slug>.png" \
  --width 1360 --height 900
```

- Never hand-count `../../` segments and never hardcode a Playwright Chromium build number; when `--project-dir` is inside a Git repository and `resolvedDir` lies outside that repository, `link-design-artifact.py` automatically writes a Git-portable in-repo file copy (`mode: "copied_external_git_safe"`) instead of a relative symlink that would dangle on GitHub or other machines (pass `--symlink` only if you intentionally want a local-only symlink).
- If the script emits a cross-drive or copy-fallback warning on stderr, record that exception in `design/NN-<slug>.md`.
- Never load multi-megabyte rendered PNGs into vision context unnecessarily; inspect HTML structure via `get_artifact` and open `previewUrl` in a browser when checking layout breakpoints.

## The 22 Verified MCP Tools (Reference)

Valid tools: `list_projects`, `get_project`, `create_project`, `delete_project`, `list_files`, `get_file`, `get_artifact`, `create_artifact`, `write_file`, `delete_file`, `search_files`, `get_active_context`, `list_skills`, `list_plugins`, `list_agents`, `collect_brief`, `confirm_brief`, `start_run`, `get_run`, `cancel_run`, `get_vela_login_status`, `start_vela_login`.

Legacy names that **do not exist** (never call them): `register_open_design_artifact`, `prepare_open_design_brief`, `check_open_design_artifact`, `export_open_design_artifact`, `create_open_design_design_system`, `set_active_design_system`, `list_open_design_skills`.
