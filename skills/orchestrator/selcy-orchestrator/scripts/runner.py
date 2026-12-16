#!/usr/bin/env python3
"""Runner adapter: one interface for delegating a SELCy skill to a headless agent CLI.

The orchestrator never builds a CLI line by hand. It calls this script with a
skill name and arguments, and gets back one JSON object, whatever agent runs the
work. That keeps the "pass only the skill invocation and NN" rule enforceable:
the prompt is rendered here from --skill/--args, never paraphrased.

Adapters: opencode, claude (Claude Code), codex (Codex CLI), agy (Antigravity CLI),
gemini (Gemini CLI). See references/runners.md for the capability matrix and what
each adapter cannot do.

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
import os
import pathlib
import re
import shutil
import subprocess
import sys

# How each agent CLI names a skill in a prompt.
SKILL_PREFIX = {
    "opencode": "@",
    "claude": "/",
    "codex": "$",
    "agy": "/",
    "gemini": "/",
}

# Permission presets. The engineer picks the level; the default is the narrowest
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
        argv = ["opencode", "run", "--format", "json"]
        if getattr(a, "agent", None):
            argv += ["--agent", a.agent]
        if resume:
            argv += ["--session", a.session]
        elif a.title:
            argv += ["--title", a.title]
        if a.model and not resume:
            argv += ["--model", a.model]
        return argv + ["--auto", prompt]
    if a.adapter == "claude":
        argv = [
            "claude", "-p", prompt, "--output-format", "json",
            "--permission-mode", "acceptEdits", "--allowedTools", CLAUDE_TOOLS,
        ]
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
    if a.adapter == "gemini":
        argv = ["gemini", "-p", prompt, "--output-format", "json", "--approval-mode", "auto_edit"]
        if resume:
            argv += ["--resume", a.session]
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
    """First non-empty string value found under any of `keys` in nested dicts/lists."""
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


def parse_json_lines(text: str) -> list[dict]:
    out: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                parsed = json.loads(line)
                if isinstance(parsed, dict):
                    out.append(parsed)
            except json.JSONDecodeError:
                pass
    return out


def parse_last_json_object(text: str) -> dict | None:
    """Parse stdout as JSON; if logs precede the JSON object, try the last JSON line."""
    stripped = text.strip()
    if not stripped:
        return None
    try:
        doc = json.loads(stripped)
        if isinstance(doc, dict):
            return doc
    except json.JSONDecodeError:
        pass
    lines = parse_json_lines(stripped)
    return lines[-1] if lines else None


def extract(a: argparse.Namespace, stdout: str, cwd: pathlib.Path) -> dict:
    info: dict = {
        "session_id": None,
        "session_id_source": None,
        "result": None,
        "cost_usd": None,
        "usage": None,
    }
    if a.adapter == "claude":
        doc = parse_last_json_object(stdout)
        if doc is not None:
            info["session_id"] = doc.get("session_id")
            info["session_id_source"] = "output.session_id" if info["session_id"] else None
            info["result"] = doc.get("result")
            info["cost_usd"] = doc.get("total_cost_usd")
            if isinstance(doc.get("usage"), dict):
                info["usage"] = doc["usage"]
    elif a.adapter == "codex":
        events = parse_json_lines(stdout)
        messages: list[str] = []
        usage: dict | None = None
        for ev in events:
            if ev.get("type") == "thread.started" and ev.get("thread_id"):
                info["session_id"], info["session_id_source"] = ev["thread_id"], "thread.started"
            elif ev.get("type") == "item.completed":
                item = ev.get("item") or {}
                if isinstance(item, dict) and item.get("type") == "agent_message" and item.get("text"):
                    messages.append(str(item["text"]))
            elif ev.get("type") == "turn.completed" and isinstance(ev.get("usage"), dict):
                usage = ev["usage"]
        if messages:
            info["result"] = "\n".join(messages).strip()
        elif stdout.strip():
            info["result"] = stdout.strip().splitlines()[-1]
        info["usage"] = usage
    elif a.adapter == "agy":
        doc = parse_last_json_object(stdout)
        if doc is not None:
            if isinstance(doc.get("conversation_id"), str) and doc["conversation_id"]:
                info["session_id"] = doc["conversation_id"]
                info["session_id_source"] = "output.conversation_id"
            else:
                sid = find_key(doc, ("conversation_id", "conversationId", "session_id", "sessionId"))
                info["session_id"], info["session_id_source"] = sid, ("output (best effort)" if sid else None)
            resp = doc.get("response") if isinstance(doc.get("response"), str) else find_key(doc, ("result", "response", "text"))
            info["result"] = resp.strip() if isinstance(resp, str) else None
            if isinstance(doc.get("usage"), dict):
                info["usage"] = doc["usage"]
    elif a.adapter == "gemini":
        doc = parse_last_json_object(stdout)
        if doc is not None:
            sid = find_key(doc, ("session_id", "sessionId"))
            info["session_id"], info["session_id_source"] = sid, ("output.session_id" if sid else None)
            resp = doc.get("response") if isinstance(doc.get("response"), str) else find_key(doc, ("response", "result", "text"))
            info["result"] = resp.strip() if isinstance(resp, str) else None
            if isinstance(doc.get("stats"), dict):
                info["usage"] = doc["stats"]
    elif a.adapter == "opencode":
        events = parse_json_lines(stdout)
        if events:
            texts: list[str] = []
            cost_total = 0.0
            saw_cost = False
            tok = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}
            saw_tok = False
            for ev in events:
                if not info["session_id"] and isinstance(ev.get("sessionID"), str):
                    info["session_id"], info["session_id_source"] = ev["sessionID"], "json.sessionID"
                part = ev.get("part") if isinstance(ev.get("part"), dict) else {}
                if ev.get("type") == "text" and isinstance(part.get("text"), str):
                    texts.append(part["text"])
                elif ev.get("type") == "step_finish":
                    if isinstance(part.get("cost"), (int, float)):
                        cost_total += float(part["cost"])
                        saw_cost = True
                    tokens = part.get("tokens")
                    if isinstance(tokens, dict):
                        saw_tok = True
                        tok["input_tokens"] += int(tokens.get("input") or 0)
                        tok["output_tokens"] += int(tokens.get("output") or 0)
                        tok["reasoning_tokens"] += int(tokens.get("reasoning") or 0)
                        cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
                        tok["cache_read_tokens"] += int(cache.get("read") or 0)
                        tok["cache_write_tokens"] += int(cache.get("write") or 0)
            info["result"] = "".join(texts).strip() or None
            if saw_cost:
                info["cost_usd"] = round(cost_total, 8)
            if saw_tok:
                info["usage"] = tok
        else:
            info["result"] = stdout.strip() or None
            m = re.search(r"\bses_[A-Za-z0-9]+", stdout)
            if m:
                info["session_id"], info["session_id_source"] = m.group(0), "output"
            elif a.title:
                listed = shutil.which("opencode")
                if listed:
                    p = subprocess.run(
                        [listed, "session", "list", "--format", "json"],
                        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=60,
                    )
                    try:
                        for row in json.loads(p.stdout or "[]"):
                            if row.get("title") == a.title:
                                info["session_id"], info["session_id_source"] = row.get("id"), "session list by title"
                                break
                    except (json.JSONDecodeError, AttributeError):
                        pass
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
    p.add_argument("--agent", help="Optional agent profile (e.g. 'build' on opencode to bypass plugin model overrides)")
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
    proc = subprocess.Popen(
        real,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,
    )
    try:
        stdout, stderr = proc.communicate(timeout=a.timeout)
    except subprocess.TimeoutExpired as exc:
        partial_out = exc.output if isinstance(exc.output, str) else (exc.output.decode("utf-8", "replace") if exc.output else "")
        partial_err = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr.decode("utf-8", "replace") if exc.stderr else "")
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=15)
        else:
            proc.kill()
        try:
            tail_out, tail_err = proc.communicate(timeout=5)
            partial_out += tail_out or ""
            partial_err += tail_err or ""
        except subprocess.TimeoutExpired:
            pass
        info = extract(a, partial_out, cwd)
        print(json.dumps(
            {**base, "ok": False, "exit_code": 124, "error": f"timed out after {a.timeout}s",
             **info, "stderr_tail": partial_err[-800:]},
            indent=2,
        ))
        return 124
    info = extract(a, stdout, cwd)
    print(json.dumps(
        {**base, "ok": proc.returncode == 0, "exit_code": proc.returncode, **info,
         "stderr_tail": stderr[-800:]},
        indent=2,
    ))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
