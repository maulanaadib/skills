#!/usr/bin/env python3
"""Collect deterministic Round 3 metrics from a finished SELCy project directory.

Reads only files and git history. It makes no model calls, so the same project
always produces the same numbers. Judgement metrics (blind defect scoring,
spec fidelity from a human walkthrough) are NOT computed here; see
docs/benchmark-round3.md.

Usage:
    python3 tools/benchmark_collect.py <project-dir> [--gate <path/to/verify-gate.py>] [--arm selcy|baseline]
Prints one JSON object. Exit 0 always unless <project-dir> is missing.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_GATE = ROOT / "skills" / "orchestrator" / "selcy-orchestrator" / "scripts" / "verify-gate.py"


def git(project: pathlib.Path, *args: str) -> str | None:
    try:
        p = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def completed_features(project: pathlib.Path) -> list[str]:
    tracker = project / "context" / "progress-tracker.md"
    if not tracker.is_file():
        return []
    text = tracker.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^##\s+Completed\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    body = m.group(1) if m else ""
    found = re.findall(r"`(\d{2}[a-z]?)-[A-Za-z0-9._-]+`", body)
    found += re.findall(r"^\s*[-*]\s*(?:feature\s+|issue\s+)?(\d{2}[a-z]?)\b(?![-:]\d)", body, re.M | re.I)
    return sorted(set(found))


def gate(project: pathlib.Path, gate_py: pathlib.Path, nn: str, has_git: bool, review_scope: str = "auto") -> dict:
    rev_dir = project / "context" / ".reviews"
    resolved_scope = review_scope
    if resolved_scope == "auto":
        has_feat = bool(list(rev_dir.glob(f"{nn}*.md"))) if rev_dir.is_dir() else False
        has_mile = bool(list(rev_dir.glob("milestone-*.md"))) if rev_dir.is_dir() else False
        resolved_scope = "milestone" if (has_mile and not has_feat) else "feature"
    cmd = [
        sys.executable, str(gate_py), str(project),
        "--mode", "post-build", "--feature", nn,
        "--review-scope", resolved_scope,
    ]
    if not has_git:
        cmd.append("--no-git")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    try:
        doc = json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"feature": nn, "ok": False, "errors": ["gate produced no JSON"], "warnings": []}
    return {"feature": nn, "ok": bool(doc.get("ok")), "errors": doc.get("errors", []),
            "warnings": doc.get("warnings", [])}


def review_stats(project: pathlib.Path, gate_py: pathlib.Path = DEFAULT_GATE) -> dict:
    import importlib.util
    vg = None
    if gate_py.is_file():
        spec = importlib.util.spec_from_file_location("_selcy_verify_gate_bc", gate_py)
        if spec and spec.loader:
            vg = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(vg)
    sev = {"blocks close": 0, "should fix": 0, "nit": 0}
    dod_answered = dod_open = 0
    rev_dir = project / "context" / ".reviews"
    files = sorted(rev_dir.glob("*.md")) if rev_dir.is_dir() else []
    for f in files:
        t = f.read_text(encoding="utf-8", errors="replace")
        if vg is not None and hasattr(vg, "count_review_findings"):
            counts = vg.count_review_findings(t)
            for k in sev:
                sev[k] += counts[k]
        else:
            sev["blocks close"] += len(re.findall(r"\bblocks[- ]close\b", t, re.I))
            sev["should fix"] += len(re.findall(r"\bshould[- ]fix\b", t, re.I))
            sev["nit"] += len(re.findall(r"\bnit\b", t, re.I))
        dod_answered += len(re.findall(r"^\s*[-*]\s*\[(?:x|X|n/a\b[^\]]*)\]", t, re.M))
        dod_open += len(re.findall(r"^\s*[-*]\s*\[\s\]", t, re.M))
    return {"review_files": len(files), "findings_by_severity": sev,
            "dod_answered": dod_answered, "dod_unanswered": dod_open}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir")
    ap.add_argument("--gate", default=str(DEFAULT_GATE))
    ap.add_argument("--arm", default="selcy", choices=("selcy", "baseline"))
    ap.add_argument("--review-scope", default="auto", choices=("auto", "feature", "milestone"))
    a = ap.parse_args()
    project = pathlib.Path(a.project_dir)
    if not project.is_dir():
        print(json.dumps({"error": f"not a directory: {project}"}))
        return 2

    has_git = git(project, "rev-parse", "--git-dir") is not None
    out: dict = {"arm": a.arm, "project": project.name, "git": has_git}
    if has_git:
        commits = (git(project, "rev-list", "--count", "HEAD") or "0")
        first = git(project, "log", "--reverse", "--format=%aI", "-1")
        last = git(project, "log", "--format=%aI", "-1")
        tags = (git(project, "tag", "--list", "feat-*") or "").splitlines()
        out.update({"commits": int(commits), "first_commit": first, "last_commit": last,
                    "feature_tags": len(tags),
                    "revert_or_fix_commits": len((git(project, "log", "--format=%s", "-i",
                                                      "--grep=^fix\\|^revert") or "").splitlines())})
    if a.arm == "selcy":
        feats = completed_features(project)
        gates = [gate(project, pathlib.Path(a.gate), nn, has_git, a.review_scope) for nn in feats]
        passed = sum(1 for g in gates if g["ok"])
        out.update({"completed_features": feats, "gate_pass": passed, "gate_total": len(gates),
                    "gate_failures": [g for g in gates if not g["ok"]], **review_stats(project, pathlib.Path(a.gate))})
        debt = project / "context" / "debt.md"
        if debt.is_file():
            t = debt.read_text(encoding="utf-8", errors="replace")
            out["debt_open"] = len(re.findall(r"status:\s*open\b", t, re.I))
            out["debt_closed"] = len(re.findall(r"status:\s*(?:resolved|closed)\b", t, re.I))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
