#!/usr/bin/env python3
"""Universal state tracker, host detector, design-approval gate, and preview prober for selcy-orchestrator.

Provides a zero-dependency (Python 3 stdlib) persistent orchestration ledger at
`context/.orchestrator-state.json` so selcy-orchestrator works identically across
every AI coding agent (Claude Code, OpenCode, Antigravity, Codex, Gemini CLI,
Orca, T3 Code, and Hermes) without requiring Hermes Kanban.

Subcommands:
    detect <project-dir>          Detect host environment, runners, design tools, and current stage
    init <project-dir>            Initialize or idempotently sync context/.orchestrator-state.json
    status <project-dir>          Emit live reconciled orchestration status JSON
    update <project-dir>          Atomically update project or feature fields in state
    approve-design <project-dir>  Record explicit engineer approval for UI design artifact(s)
    probe-preview --url <URL>     Verify a preview server responds over HTTP before reporting it

Exit codes:
    0 = success / probe OK
    1 = state missing, unapproved/missing design artifact, or preview probe failed
    2 = invalid CLI arguments
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import urllib.error
import urllib.request
import urllib.parse

STATE_REL_PATH = pathlib.Path("context") / ".orchestrator-state.json"
SPEC_NAME_RE = re.compile(r"^(\d{2}[a-z]?)-(.+)\.md$")
DESIGN_CADENCE_RE = re.compile(
    r"(?:^|\*\*|\b)design\s+cadence(?:\*\*)?\s*:\s*`?(upfront-all|per-feature)`?",
    re.I | re.M,
)
DESIGN_BACKEND_RE = re.compile(
    r"(?:^|\*\*|\b)design\s+backend(?:\*\*)?\s*:\s*`?(open-design-windows|open-design|impeccable-prototype|static-html-fallback|declined)`?",
    re.I | re.M,
)
EMPTY_DESIGN_REF_LINE_RE = re.compile(
    r"^(?:none|n/?a|not\s+applicable)\.?(?:\s*(?:\([^)]*\)|[—–:-]\s*.*))?$",
    re.I,
)
VALID_FEATURE_STATUSES = (
    "pending",
    "designing",
    "awaiting_design_approval",
    "in_progress",
    "review",
    "blocked",
    "done",
)
VALID_DELEGATIONS = (
    "native-subagent",
    "cli-runner",
    "orca-worker",
    "auto",
)
KNOWN_RUNNERS = ("opencode", "claude", "agy", "codex", "gemini")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current is not None:
                sections[current.lower()] = "\n".join(buf).strip()
            current = m.group(1)
            buf = []
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current.lower()] = "\n".join(buf).strip()
    return sections


def is_empty_design_reference(body: str) -> bool:
    cleaned = re.sub(r"<!--[\s\S]*?-->", "", body).strip()
    if not cleaned:
        return True
    for raw_line in cleaned.splitlines():
        ln = raw_line.strip()
        if not ln:
            continue
        ln = re.sub(r"^[-*]\s+", "", ln).strip()
        ln = re.sub(
            r"^([_*`]+)(none\.?|n/?a\.?|not\s+applicable\.?)\1(?=\s|$|[.(—–:-])",
            r"\2",
            ln,
            flags=re.I,
        )
        ln = ln.strip("_*`").strip()
        if not EMPTY_DESIGN_REF_LINE_RE.match(ln):
            return False
    return True


def spec_requires_design(spec_path: pathlib.Path) -> bool:
    sections = parse_sections(spec_path.read_text(encoding="utf-8", errors="replace"))
    if "design reference" not in sections:
        return False
    return not is_empty_design_reference(sections.get("design reference", ""))


def read_design_cadence(project_dir: pathlib.Path) -> str:
    ui_ctx = project_dir / "context" / "ui-context.md"
    if not ui_ctx.is_file():
        return "unset"
    m = DESIGN_CADENCE_RE.search(ui_ctx.read_text(encoding="utf-8", errors="replace"))
    return m.group(1).lower() if m else "unset"


def read_design_backend(project_dir: pathlib.Path) -> str:
    ui_ctx = project_dir / "context" / "ui-context.md"
    if not ui_ctx.is_file():
        return "unset"
    m = DESIGN_BACKEND_RE.search(ui_ctx.read_text(encoding="utf-8", errors="replace"))
    return m.group(1).lower() if m else "unset"


def parse_completed_ids(project_dir: pathlib.Path) -> set[str]:
    tracker = project_dir / "context" / "progress-tracker.md"
    if not tracker.is_file():
        return set()
    sections = parse_sections(tracker.read_text(encoding="utf-8", errors="replace"))
    body = sections.get("completed", "")
    found = set(re.findall(r"`(\d{2}[a-z]?)-[A-Za-z0-9._-]+`", body))
    found.update(
        re.findall(r"^\s*[-*]\s*(?:feature\s+|issue\s+)?(\d{2}[a-z]?)\b(?![-:]\d)", body, re.M | re.I)
    )
    return {x.lower() for x in found}


def find_impeccable_cli(project_dir: pathlib.Path) -> str | None:
    env_bin = os.environ.get("IMPECCABLE_BIN")
    if env_bin and pathlib.Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("impeccable")
    if on_path:
        return on_path
    names = ("impeccable.cmd", "impeccable") if os.name == "nt" else ("impeccable",)
    home = pathlib.Path(os.path.expanduser("~"))
    bases = [
        project_dir / ".agents" / "skills" / "impeccable" / "scripts",
        project_dir / ".claude" / "skills" / "impeccable" / "scripts",
        home / ".agents" / "skills" / "impeccable" / "scripts",
        home / ".claude" / "skills" / "impeccable" / "scripts",
    ]
    for base in bases:
        for nm in names:
            cand = base / nm
            if cand.is_file():
                return str(cand)
    return None


def find_impeccable_skill(project_dir: pathlib.Path) -> str | None:
    home = pathlib.Path(os.path.expanduser("~"))
    candidates = [
        project_dir / ".agents" / "skills" / "impeccable" / "SKILL.md",
        project_dir / ".claude" / "skills" / "impeccable" / "SKILL.md",
        home / ".agents" / "skills" / "impeccable" / "SKILL.md",
        home / ".claude" / "skills" / "impeccable" / "SKILL.md",
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand.parent)
    return None


def detect_open_design_host() -> tuple[bool, list[str]]:
    override = os.environ.get("SELCY_OPEN_DESIGN_MCP", "").strip().lower()
    if override in ("0", "false", "no", "off"):
        return False, []
    signals: list[str] = []
    if override in ("1", "true", "yes", "on"):
        signals.append("env:SELCY_OPEN_DESIGN_MCP")
    daemon_url = os.environ.get("OD_DAEMON_URL", "").strip()
    if daemon_url:
        signals.append("env:OD_DAEMON_URL")
    od_data_dir = os.environ.get("OD_DATA_DIR", "").strip()
    if od_data_dir and pathlib.Path(od_data_dir).is_dir():
        signals.append("env:OD_DATA_DIR")
    if shutil.which("od"):
        signals.append("bin:od")
    home_od = pathlib.Path(os.path.expanduser("~")) / "open-design" / ".od"
    if home_od.is_dir():
        signals.append("dir:~/open-design/.od")

    host, port = "127.0.0.1", 7456
    if daemon_url:
        parsed = urllib.parse.urlparse(daemon_url)
        if parsed.hostname:
            host = parsed.hostname
        if parsed.port:
            port = parsed.port
    try:
        with socket.create_connection((host, port), timeout=0.15):
            signals.append(f"tcp:{host}:{port}")
    except OSError:
        pass
    return bool(signals), signals


def scan_specs(project_dir: pathlib.Path) -> list[dict]:
    specs_dir = project_dir / "context" / "feature-specs"
    if not specs_dir.is_dir():
        return []
    design_dir = project_dir / "design"
    completed = parse_completed_ids(project_dir)
    items: list[dict] = []
    for p in sorted(specs_dir.glob("*.md")):
        m = SPEC_NAME_RE.match(p.name)
        if not m:
            continue
        fid = m.group(1).lower()
        slug = m.group(2)
        needs_design = spec_requires_design(p)
        design_notes = sorted(design_dir.glob(f"{fid}-*.md")) if design_dir.is_dir() else []
        ref_htmls = sorted(design_dir.glob(f"{fid}-*-ref.html")) if design_dir.is_dir() else []
        declined = False
        if design_notes:
            first_line = (
                design_notes[0].read_text(encoding="utf-8", errors="replace").splitlines()[:1]
            )
            declined = bool(first_line and "DECLINED" in first_line[0])
        has_design_artifacts = bool(design_notes and (declined or ref_htmls))
        items.append({
            "id": fid,
            "slug": slug,
            "spec": f"context/feature-specs/{p.name}",
            "needs_design": needs_design,
            "has_design_artifacts": has_design_artifacts,
            "design_declined": declined,
            "tracker_completed": fid in completed,
        })
    return items


def load_state(project_dir: pathlib.Path) -> dict | None:
    path = project_dir / STATE_REL_PATH
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def save_state(project_dir: pathlib.Path, state: dict) -> pathlib.Path:
    path = project_dir / STATE_REL_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = utc_now()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def cmd_detect(args: argparse.Namespace) -> int:
    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(f"ERROR: project directory not found: {project_dir}", file=sys.stderr)
        return 2

    hermes_kanban_active = bool(
        os.environ.get("HERMES_KANBAN_TASK") or os.environ.get("HERMES_KANBAN_WORKSPACE")
    )
    hermes_cli = shutil.which("hermes")
    orca_active = bool(
        os.environ.get("ORCA_CLI_COMMAND")
        or os.environ.get("ORCA_TERMINAL_HANDLE")
        or os.environ.get("ORCA_DEV_REPO_ROOT")
    )
    t3code_active = any(
        k.upper().startswith(("T3CODE", "T3_CODE")) for k in os.environ
    )

    if hermes_kanban_active:
        host_hint = "hermes"
        state_backend = "hermes-kanban"
    elif orca_active:
        host_hint = "orca"
        state_backend = "universal-json"
    elif t3code_active:
        host_hint = "t3code"
        state_backend = "universal-json"
    else:
        host_hint = "universal"
        state_backend = "universal-json"

    runners = {name: shutil.which(name) for name in KNOWN_RUNNERS}
    installed_runners = [name for name, path in runners.items() if path]
    impeccable_cli = find_impeccable_cli(project_dir)
    impeccable_skill = find_impeccable_skill(project_dir)
    impeccable_installed = bool(impeccable_cli or impeccable_skill)
    open_design_detected, open_design_signals = detect_open_design_host()
    od_backend_id = "open-design-windows" if os.name == "nt" else "open-design"
    if open_design_detected:
        recommended_backend = od_backend_id
        available_options = [od_backend_id, "impeccable-prototype", "static-html-fallback", "declined"]
    else:
        recommended_backend = "impeccable-prototype" if impeccable_installed else "static-html-fallback"
        available_options = ["impeccable-prototype", "static-html-fallback", od_backend_id, "declined"]
    ratified_backend = read_design_backend(project_dir)

    prd_exists = (project_dir / "docs" / "prd.md").is_file()
    tracker_exists = (project_dir / "context" / "progress-tracker.md").is_file()
    state = load_state(project_dir)
    specs = scan_specs(project_dir)
    cadence = read_design_cadence(project_dir)
    if cadence == "unset" and state:
        cadence = state.get("design_cadence", "unset")

    state_feats = (state or {}).get("features", {})
    ui_features = [s["id"] for s in specs if s["needs_design"]]
    undesigned_ui = [s["id"] for s in specs if s["needs_design"] and not s["has_design_artifacts"]]
    unapproved_ui = [
        s["id"]
        for s in specs
        if s["needs_design"]
        and not s["design_declined"]
        and not bool(state_feats.get(s["id"], {}).get("design_approved", False))
    ]
    completed = [s["id"] for s in specs if s["tracker_completed"]]
    pending = [s["id"] for s in specs if not s["tracker_completed"]]

    rev_dir = project_dir / "context" / ".reviews"
    milestone_reviews = sorted(p.name for p in rev_dir.glob("milestone-*.md")) if rev_dir.is_dir() else []

    if not tracker_exists and not prd_exists:
        stage = "empty"
    elif not tracker_exists and prd_exists:
        stage = "prd-only"
    elif not specs:
        stage = "needs-bootstrap"
    elif cadence == "upfront-all" and (undesigned_ui or unapproved_ui):
        stage = "needs-upfront-design"
    elif pending:
        stage = "ready-for-waves"
    elif not milestone_reviews:
        stage = "ready-for-milestone-review"
    else:
        stage = "ready-for-finish"

    payload = {
        "ok": True,
        "project_dir": str(project_dir),
        "host": {
            "detected": host_hint,
            "hermes_kanban_active": hermes_kanban_active,
            "hermes_cli_present": bool(hermes_cli),
            "orca_active": orca_active,
            "t3code_active": t3code_active,
            "recommended_state_backend": state_backend,
        },
        "runners": {
            "installed": installed_runners,
            "paths": runners,
        },
        "design": {
            "cadence": cadence,
            "recommended_cadence": "upfront-all",
            "backend": ratified_backend,
            "open_design_detected": open_design_detected,
            "open_design_signals": open_design_signals,
            "impeccable_cli": impeccable_cli,
            "impeccable_installed": impeccable_installed,
            "recommended_backend": recommended_backend,
            "available_options": available_options,
            "ui_features": ui_features,
            "undesigned_ui_features": undesigned_ui,
            "unapproved_ui_features": unapproved_ui,
        },
        "pipeline": {
            "stage": stage,
            "prd_exists": prd_exists,
            "tracker_exists": tracker_exists,
            "state_file_exists": state is not None,
            "spec_count": len(specs),
            "completed_features": completed,
            "pending_features": pending,
            "milestone_reviews": milestone_reviews,
        },
    }
    print(json.dumps(payload, indent=2))
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(f"ERROR: project directory not found: {project_dir}", file=sys.stderr)
        return 2

    existing = load_state(project_dir) or {}
    specs = scan_specs(project_dir)
    cadence = args.design_cadence or read_design_cadence(project_dir)
    if cadence == "unset":
        cadence = existing.get("design_cadence", "upfront-all")

    existing_feats = existing.get("features", {})
    features: dict[str, dict] = {}
    for s in specs:
        fid = s["id"]
        prev = existing_feats.get(fid, {})
        if s["tracker_completed"]:
            status = "done"
        elif prev.get("status") in VALID_FEATURE_STATUSES and prev.get("status") != "done":
            status = prev["status"]
        elif s["needs_design"] and s["has_design_artifacts"] and not s["design_declined"] and not prev.get("design_approved", False):
            status = "awaiting_design_approval"
        else:
            status = "pending"

        features[fid] = {
            "slug": s["slug"],
            "spec": s["spec"],
            "status": status,
            "needs_design": s["needs_design"],
            "has_design_artifacts": s["has_design_artifacts"],
            "design_approved": bool(prev.get("design_approved", False) or s["design_declined"]),
            "design_approved_at": prev.get("design_approved_at"),
            "design_session_id": prev.get("design_session_id"),
            "session_id": prev.get("session_id"),
            "review_session_id": prev.get("review_session_id"),
            "test_session_id": prev.get("test_session_id"),
            "block_reason": prev.get("block_reason") if status == "blocked" else None,
            "note": prev.get("note"),
        }

    # Preserve any custom feature entries not matched on disk only if explicitly present
    state = {
        "schema_version": 1,
        "project": project_dir.name,
        "host": args.host or existing.get("host", "universal"),
        "state_backend": args.state_backend or existing.get("state_backend", "universal-json"),
        "delegation": args.delegation or existing.get("delegation", "auto"),
        "runner": args.runner if args.runner is not None else existing.get("runner"),
        "milestone": args.milestone if args.milestone is not None else existing.get("milestone"),
        "concurrency": args.concurrency if args.concurrency is not None else existing.get("concurrency", 2),
        "design_cadence": cadence,
        "stage": existing.get("stage", "waves"),
        "preview": {
            "url": args.preview_url if args.preview_url is not None else existing.get("preview", {}).get("url"),
            "dev_credentials": args.dev_creds if args.dev_creds is not None else existing.get("preview", {}).get("dev_credentials"),
        },
        "features": features,
        "created_at": existing.get("created_at") or utc_now(),
    }
    saved = save_state(project_dir, state)
    print(json.dumps({"ok": True, "state_file": str(saved), "state": state}, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project_dir = pathlib.Path(args.project_dir).resolve()
    state = load_state(project_dir)
    if state is None:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Missing {STATE_REL_PATH.as_posix()} (run `orch-state.py init <project-dir>` first)",
                },
                indent=2,
            )
        )
        return 1

    specs = {s["id"]: s for s in scan_specs(project_dir)}
    counts = {st: 0 for st in VALID_FEATURE_STATUSES}
    unapproved_designs: list[str] = []
    blocked_features: list[dict] = []

    for fid, fdata in state.get("features", {}).items():
        live = specs.get(fid)
        if live and live["tracker_completed"]:
            fdata["status"] = "done"
        if live:
            fdata["needs_design"] = live["needs_design"]
            fdata["has_design_artifacts"] = live["has_design_artifacts"]
            if live["design_declined"]:
                fdata["design_approved"] = True
        st = fdata.get("status", "pending")
        counts[st] = counts.get(st, 0) + 1
        if fdata.get("needs_design") and not fdata.get("design_approved"):
            unapproved_designs.append(fid)
        if st == "blocked":
            blocked_features.append({"feature": fid, "reason": fdata.get("block_reason")})

    payload = {
        "ok": True,
        "state_file": str(project_dir / STATE_REL_PATH),
        "project": state.get("project"),
        "host": state.get("host"),
        "state_backend": state.get("state_backend"),
        "delegation": state.get("delegation"),
        "runner": state.get("runner"),
        "milestone": state.get("milestone"),
        "design_cadence": state.get("design_cadence"),
        "stage": state.get("stage"),
        "preview": state.get("preview", {}),
        "summary": {
            "total": len(state.get("features", {})),
            "counts": counts,
            "unapproved_designs": unapproved_designs,
            "blocked": blocked_features,
        },
        "features": state.get("features", {}),
    }
    print(json.dumps(payload, indent=2))
    return 0


def parse_bool(val: str) -> bool:
    low = val.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise argparse.ArgumentTypeError(f"expected true/false, got '{val}'")


def cmd_update(args: argparse.Namespace) -> int:
    project_dir = pathlib.Path(args.project_dir).resolve()
    state = load_state(project_dir)
    if state is None:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Missing {STATE_REL_PATH.as_posix()} (run `orch-state.py init <project-dir>` first)",
                },
                indent=2,
            )
        )
        return 1

    if args.stage:
        state["stage"] = args.stage
    if args.milestone is not None:
        state["milestone"] = args.milestone
    if args.host:
        state["host"] = args.host
    if args.delegation:
        state["delegation"] = args.delegation
    if args.runner is not None:
        state["runner"] = args.runner
    if args.design_cadence:
        state["design_cadence"] = args.design_cadence
    if args.preview_url is not None:
        state.setdefault("preview", {})["url"] = args.preview_url
    if args.dev_creds is not None:
        state.setdefault("preview", {})["dev_credentials"] = args.dev_creds

    specs = {s["id"]: s for s in scan_specs(project_dir)}
    for f_id, f_entry in state.get("features", {}).items():
        live_s = specs.get(f_id)
        if live_s:
            f_entry["needs_design"] = live_s["needs_design"]
            f_entry["has_design_artifacts"] = live_s["has_design_artifacts"]

    if args.feature:
        fid = args.feature.lower()
        if not re.match(r"^\d{2}[a-z]?$", fid):
            print(f"ERROR: --feature '{args.feature}' must be zero-padded (e.g. 01 or 02a)", file=sys.stderr)
            return 2
        feats = state.setdefault("features", {})
        entry = feats.setdefault(
            fid,
            {
                "slug": fid,
                "spec": None,
                "status": "pending",
                "needs_design": False,
                "has_design_artifacts": False,
                "design_approved": False,
                "design_approved_at": None,
                "design_session_id": None,
                "session_id": None,
                "review_session_id": None,
                "test_session_id": None,
                "block_reason": None,
                "note": None,
            },
        )
        if args.status:
            entry["status"] = args.status
            if args.status in ("done", "in_progress", "pending") and args.block_reason is None:
                entry["block_reason"] = None
        if args.session_id is not None:
            entry["session_id"] = args.session_id
        if args.design_session_id is not None:
            entry["design_session_id"] = args.design_session_id
        if args.review_session_id is not None:
            entry["review_session_id"] = args.review_session_id
        if args.test_session_id is not None:
            entry["test_session_id"] = args.test_session_id
        if args.design_approved is not None:
            entry["design_approved"] = args.design_approved
            entry["design_approved_at"] = utc_now() if args.design_approved else None
        if args.block_reason is not None:
            entry["block_reason"] = args.block_reason
        if args.note is not None:
            entry["note"] = args.note

    saved = save_state(project_dir, state)
    print(json.dumps({"ok": True, "state_file": str(saved), "state": state}, indent=2))
    return 0


def cmd_approve_design(args: argparse.Namespace) -> int:
    project_dir = pathlib.Path(args.project_dir).resolve()
    state = load_state(project_dir)
    if state is None:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Missing {STATE_REL_PATH.as_posix()} (run `orch-state.py init <project-dir>` first)",
                },
                indent=2,
            )
        )
        return 1

    specs = {s["id"]: s for s in scan_specs(project_dir)}
    feats = state.get("features", {})
    for f_id, f_entry in feats.items():
        live_s = specs.get(f_id)
        if live_s:
            f_entry["needs_design"] = live_s["needs_design"]
            f_entry["has_design_artifacts"] = live_s["has_design_artifacts"]
    if args.feature.lower() == "all":
        targets = [fid for fid, fd in feats.items() if fd.get("needs_design")]
    else:
        fid = args.feature.lower()
        if fid not in feats:
            print(
                json.dumps({"ok": False, "error": f"Feature '{fid}' not found in state"}, indent=2)
            )
            return 1
        targets = [fid]

    if not targets:
        print(json.dumps({"ok": True, "approved": [], "note": "No UI features require design approval"}, indent=2))
        return 0

    missing_artifacts: list[str] = []
    for fid in targets:
        live = specs.get(fid)
        has_art = bool(live and live["has_design_artifacts"])
        if not has_art and not args.force:
            missing_artifacts.append(fid)

    if missing_artifacts:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": (
                        "Cannot approve design before prototype artifacts (design/<NN>-*.md + -ref.html) exist on disk for: "
                        + ", ".join(missing_artifacts)
                    ),
                    "missing_artifacts": missing_artifacts,
                },
                indent=2,
            )
        )
        return 1

    now = utc_now()
    for fid in targets:
        entry = feats[fid]
        entry["has_design_artifacts"] = True
        entry["design_approved"] = True
        entry["design_approved_at"] = now
        if entry.get("status") in ("designing", "awaiting_design_approval"):
            entry["status"] = "pending"
        if args.note:
            entry["note"] = args.note

    saved = save_state(project_dir, state)
    print(
        json.dumps(
            {
                "ok": True,
                "state_file": str(saved),
                "approved": targets,
                "approved_at": now,
            },
            indent=2,
        )
    )
    return 0


def cmd_probe_preview(args: argparse.Namespace) -> int:
    url = args.url.strip()
    if not re.match(r"^https?://", url, re.I):
        print("ERROR: --url must start with http:// or https://", file=sys.stderr)
        return 2

    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "selcy-orch-probe/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            status = getattr(resp, "status", resp.getcode())
            ctype = resp.headers.get("Content-Type", "")
            ok = 200 <= int(status) < 400
            payload = {
                "ok": ok,
                "url": url,
                "status": int(status),
                "content_type": ctype,
            }
            print(json.dumps(payload, indent=2))
            return 0 if ok else 1
    except urllib.error.HTTPError as exc:
        payload = {"ok": False, "url": url, "status": exc.code, "error": str(exc.reason)}
        print(json.dumps(payload, indent=2))
        return 1
    except Exception as exc:
        payload = {"ok": False, "url": url, "status": None, "error": str(exc)}
        print(json.dumps(payload, indent=2))
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_det = sub.add_parser("detect", help="Detect host, runners, design tools, and pipeline stage")
    p_det.add_argument("project_dir")
    p_det.set_defaults(func=cmd_detect)

    p_init = sub.add_parser("init", help="Initialize or sync context/.orchestrator-state.json")
    p_init.add_argument("project_dir")
    p_init.add_argument("--host")
    p_init.add_argument("--state-backend", choices=("universal-json", "hermes-kanban"))
    p_init.add_argument("--delegation", choices=VALID_DELEGATIONS)
    p_init.add_argument("--runner")
    p_init.add_argument("--design-cadence", choices=("upfront-all", "per-feature"))
    p_init.add_argument("--milestone")
    p_init.add_argument("--concurrency", type=int)
    p_init.add_argument("--preview-url")
    p_init.add_argument("--dev-creds")
    p_init.set_defaults(func=cmd_init)

    p_st = sub.add_parser("status", help="Emit live orchestration status JSON")
    p_st.add_argument("project_dir")
    p_st.set_defaults(func=cmd_status)

    p_up = sub.add_parser("update", help="Atomically update project or feature state")
    p_up.add_argument("project_dir")
    p_up.add_argument("--stage")
    p_up.add_argument("--milestone")
    p_up.add_argument("--host")
    p_up.add_argument("--delegation", choices=VALID_DELEGATIONS)
    p_up.add_argument("--runner")
    p_up.add_argument("--design-cadence", choices=("upfront-all", "per-feature"))
    p_up.add_argument("--preview-url")
    p_up.add_argument("--dev-creds")
    p_up.add_argument("--feature")
    p_up.add_argument("--status", choices=VALID_FEATURE_STATUSES)
    p_up.add_argument("--session-id")
    p_up.add_argument("--design-session-id")
    p_up.add_argument("--review-session-id")
    p_up.add_argument("--test-session-id")
    p_up.add_argument("--design-approved", type=parse_bool)
    p_up.add_argument("--block-reason")
    p_up.add_argument("--note")
    p_up.set_defaults(func=cmd_update)

    p_ap = sub.add_parser("approve-design", help="Approve UI design artifacts for one or all features")
    p_ap.add_argument("project_dir")
    p_ap.add_argument("--feature", required=True, help="Feature ID (e.g. 01, 02a) or 'all'")
    p_ap.add_argument("--note")
    p_ap.add_argument("--force", action="store_true", help="Override disk artifact check (test only)")
    p_ap.set_defaults(func=cmd_approve_design)

    p_pr = sub.add_parser("probe-preview", help="Probe a preview server URL over HTTP")
    p_pr.add_argument("--url", required=True)
    p_pr.add_argument("--timeout", type=float, default=5.0)
    p_pr.set_defaults(func=cmd_probe_preview)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
