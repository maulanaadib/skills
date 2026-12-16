#!/usr/bin/env python3
"""Runner adapter: one interface for delegating a SELCy skill to a headless agent CLI.

The orchestrator never builds a CLI line by hand. It calls this script with a
skill name and arguments, and gets back one JSON object, whatever agent runs the
work. That keeps the "pass only the skill invocation and NN" rule enforceable:
the prompt is rendered here from --skill/--args, never paraphrased.

Adapters: opencode, claude (Claude Code), codex (Codex CLI), agy (Antigravity CLI).
See references/runners.md for the capability matrix and what each adapter cannot do.

Usage:
    runner.py <adapter> spawn  --project-dir D --skill selcy-implement --args 04 \
                               [--title P-04-slug] [--model M] [--timeout 3600] [--dry-run]
    runner.py <adapter> resume --project-dir D --session ID --skill selcy-debug [--args ...]
    runner.py <adapter> spawn  --project-dir D --prompt "echo ready"    # probe only

Exit code: the agent CLI's own code (0 = turn finished), 124 on timeout,
127 when the CLI is not on PATH, 2 on bad arguments.
Stdout is always exactly one JSON object.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

# How each agent CLI names a skill in a prompt.
SKILL_PREFIX = {"opencode": "@", "claude": "/", "codex": "$", "agy": "/"}

# --permissions presets. The engineer picks the level; the default is the narrowest
# one that still lets a builder run tests and commit.
CLAUDE_TOOLS = "Read,Edit,Write,Glob,Grep,Bash"


def render_prompt(adapter: str, skill: str | None, args: str | None, prompt: str | None) -> str:
    if prompt:
        return prompt
    if not skill:
        raise SystemExit("runner: pass --skill (with optional --args) or --prompt")
    text = f"{SKILL_PREFIX[adapter]}{skill}"
    return f"{text} {args}".strip() if args else text


def build_argv(a: argparse.Namespace, prompt: str) -> list[str]:
    resume = a.action == "resume"
    if resume and not a.session:
        raise SystemExit("runner: resume needs --session")
    if a.adapter == "opencode":
        argv = ["opencode", "run"]
        if resume:
            argv += ["--session", a.session]
        elif a.title:
            argv += ["--title", a.title]
        if a.model and not resume:
            argv += ["--model", a.model]
        return argv + ["--auto", prompt]
    if a.adapter == "claude":
        argv = ["claude", "-p", prompt, "--output-format", "json",
                "--permission-mode", "acceptEdits", "--allowedTools", CLAUDE_TOOLS]
        if resume:
            argv += ["--resume", a.session]
        elif a.title:
            argv += ["--name", a.title]
        if a.model:
            argv += ["--model", a.model]
        return argv
    if a.adapter == "codex":
        argv = ["codex", "exec"]
        if resume:
            argv += ["resume", a.session]
        argv += ["--json", "--sandbox", "workspace-write"]
        if a.model:
            argv += ["--model", a.model]
        return argv + [prompt]
    if a.adapter == "agy":
        argv = ["agy", "--print", prompt, "--output-format", "json", "--mode", "accept-edits"]
        if resume:
            argv += ["--conversation", a.session]
        if a.model:
            argv += ["--model", a.model]
        return argv
    raise SystemExit(f"runner: unknown adapter {a.adapter}")


def resolve_exe(argv: list[str]) -> list[str] | None:
    exe = shutil.which(argv[0])
    if not exe:
        return None
    if exe.lower().endswith(".ps1"):
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", exe] + argv[1:]
    return [exe] + argv[1:]


def find_key(obj, keys: tuple[str, ...]):
    """First value found under any of `keys`, searching nested dicts and lists."""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and isinstance(obj[k], str) and obj[k]:
                return obj[k]
        for v in obj.values():
            hit = find_key(v, keys)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = find_key(v, keys)
            if hit:
                return hit
    return None


def parse_json_lines(text: str) -> list:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def extract(a: argparse.Namespace, stdout: str, cwd: pathlib.Path) -> dict:
    info = {"session_id": None, "session_id_source": None, "result": None, "cost_usd": None}
    if a.adapter == "claude":
        try:
            doc = json.loads(stdout)
        except json.JSONDecodeError:
            return info
        info["session_id"] = doc.get("session_id")
        info["session_id_source"] = "output.session_id" if info["session_id"] else None
        info["result"] = doc.get("result")
        info["cost_usd"] = doc.get("total_cost_usd")
    elif a.adapter == "codex":
        for ev in parse_json_lines(stdout):
            if ev.get("type") == "thread.started" and ev.get("thread_id"):
                info["session_id"], info["session_id_source"] = ev["thread_id"], "thread.started"
        info["result"] = stdout.strip().splitlines()[-1] if stdout.strip() else None
    elif a.adapter == "agy":
        try:
            doc = json.loads(stdout)
        except json.JSONDecodeError:
            doc = None
        if doc is not None:
            sid = find_key(doc, ("conversation_id", "conversationId", "session_id", "sessionId"))
            info["session_id"], info["session_id_source"] = sid, ("output (best effort)" if sid else None)
            info["result"] = find_key(doc, ("result", "response", "text"))
    elif a.adapter == "opencode":
        info["result"] = stdout.strip() or None
        m = re.search(r"\bses_[A-Za-z0-9]+", stdout)
        if m:
            info["session_id"], info["session_id_source"] = m.group(0), "output"
        elif a.title:  # no id printed; look the title up
            listed = shutil.which("opencode")
            if listed:
                p = subprocess.run([listed, "session", "list", "--format", "json"], cwd=cwd,
                                   capture_output=True, text=True, timeout=60)
                try:
                    for row in json.loads(p.stdout or "[]"):
                        if row.get("title") == a.title:
                            info["session_id"], info["session_id_source"] = row.get("id"), "session list by title"
                            break
                except (json.JSONDecodeError, AttributeError):
                    pass
        elif a.session:
            info["session_id"], info["session_id_source"] = a.session, "--session"
    if a.action == "resume" and not info["session_id"]:
        info["session_id"], info["session_id_source"] = a.session, "--session"
    return info


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("adapter", choices=sorted(SKILL_PREFIX))
    p.add_argument("action", choices=("spawn", "resume"))
    p.add_argument("--project-dir", required=True)
    p.add_argument("--skill")
    p.add_argument("--args")
    p.add_argument("--prompt", help="raw prompt for probes only; real work uses --skill/--args")
    p.add_argument("--title")
    p.add_argument("--model")
    p.add_argument("--session")
    p.add_argument("--timeout", type=int, default=3600)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    cwd = pathlib.Path(a.project_dir)
    if not cwd.is_dir():
        print(json.dumps({"ok": False, "error": f"project dir not found: {cwd}"}))
        return 2
    prompt = render_prompt(a.adapter, a.skill, a.args, a.prompt)
    argv = build_argv(a, prompt)
    base = {"adapter": a.adapter, "action": a.action, "cwd": str(cwd), "argv": argv, "prompt": prompt}

    if a.dry_run:
        print(json.dumps({**base, "ok": True, "dry_run": True}, indent=2))
        return 0
    real = resolve_exe(argv)
    if real is None:
        print(json.dumps({**base, "ok": False, "exit_code": 127, "error": f"'{argv[0]}' not found on PATH"}))
        return 127
    try:
        proc = subprocess.run(real, cwd=cwd, capture_output=True, text=True, timeout=a.timeout,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print(json.dumps({**base, "ok": False, "exit_code": 124, "error": f"timed out after {a.timeout}s"}))
        return 124
    info = extract(a, proc.stdout, cwd)
    print(json.dumps({**base, "ok": proc.returncode == 0, "exit_code": proc.returncode, **info,
                      "stderr_tail": proc.stderr[-800:]}, indent=2))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
