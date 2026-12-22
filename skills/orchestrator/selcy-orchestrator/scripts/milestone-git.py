#!/usr/bin/env python3
"""Mechanical git workflow helper for SELCy milestone integration branches and PRs.

Implements the milestone-to-PR model so autonomous workers stay fast inside a
milestone while a human reviews one cohesive PR per milestone before it hits main:
  - milestone/<slug>  : integration branch for a group of features
  - feat/<NN>-<slug>  : short-lived feature branch in an isolated git worktree
  - merge-feature     : verifies verify-gate.py post-build before --no-ff merge;
                        aborts cleanly on any conflict (no silent resolution)
  - finish            : verifies all milestone features, builds the PR summary
                        (specs, Check When Done/DoD status, reviews, debt, diff),
                        optionally tags locally and opens a PR via `gh`. Never
                        auto-merges into base (`main`).

Usage:
    milestone-git.py start            --project-dir D --milestone m1-auth [--base main]
    milestone-git.py feature-worktree --project-dir D --milestone m1-auth --feature 01 [--slug login] [--worktree-dir ../wt-01]
    milestone-git.py merge-feature    --project-dir D --milestone m1-auth --feature 01 --branch feat/01-login [--worktree ../wt-01]
    milestone-git.py finish           --project-dir D --milestone m1-auth --features 01,02 [--base main] [--body-file path] [--tag] [--open-pr] [--draft]

Stdout is always exactly one JSON object. Exit 0 on success, 1 on failure, 2 on bad args.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
VERIFY_GATE = SCRIPT_DIR / "verify-gate.py"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def git(cwd: pathlib.Path, *args: str) -> tuple[int, str, str]:
    p = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def emit(payload: dict, code: int) -> int:
    print(json.dumps(payload, indent=2))
    return code


def milestone_branch_name(milestone: str) -> str:
    clean = milestone.strip()
    if clean.startswith("milestone/"):
        clean = clean[len("milestone/"):]
    if not SLUG_RE.match(clean):
        raise SystemExit(f"Invalid milestone slug '{milestone}' (expected lowercase [a-z0-9._-])")
    return f"milestone/{clean}"


def branch_exists(cwd: pathlib.Path, branch: str) -> bool:
    rc, _, _ = git(cwd, "rev-parse", "--verify", f"refs/heads/{branch}")
    return rc == 0


def is_clean(cwd: pathlib.Path) -> tuple[bool, list[str]]:
    rc, out, _ = git(cwd, "status", "--porcelain")
    if rc != 0:
        return False, ["git status failed"]
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return len(lines) == 0, lines


def run_verify_gate(
    target_dir: pathlib.Path,
    nn: str,
    expected_branch: str | None = None,
    review_scope: str = "feature",
    milestone: str | None = None,
    allow_same_model_review: bool = False,
) -> tuple[bool, dict]:
    cmd = [
        sys.executable, str(VERIFY_GATE), str(target_dir),
        "--mode", "post-build", "--feature", nn,
        "--review-scope", review_scope,
    ]
    if expected_branch:
        cmd += ["--expected-branch", expected_branch]
    if milestone:
        cmd += ["--milestone", milestone]
    if allow_same_model_review:
        cmd += ["--allow-same-model-review"]
    p = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120
    )
    try:
        doc = json.loads(p.stdout)
    except json.JSONDecodeError:
        doc = {"ok": False, "errors": [p.stderr.strip() or "verify-gate produced no JSON"]}
    return p.returncode == 0 and bool(doc.get("ok")), doc


def cmd_start(a: argparse.Namespace) -> int:
    cwd = pathlib.Path(a.project_dir).resolve()
    if not cwd.is_dir():
        return emit({"ok": False, "error": f"project dir not found: {cwd}"}, 2)
    m_branch = milestone_branch_name(a.milestone)
    clean, dirty = is_clean(cwd)
    if not clean:
        return emit({"ok": False, "action": "start", "error": "working tree is not clean", "dirty": dirty}, 1)
    if not branch_exists(cwd, a.base):
        return emit({"ok": False, "action": "start", "error": f"base branch '{a.base}' does not exist"}, 1)

    created = False
    if branch_exists(cwd, m_branch):
        rc, _, err = git(cwd, "checkout", m_branch)
    else:
        rc, _, err = git(cwd, "checkout", "-b", m_branch, a.base)
        created = True
    if rc != 0:
        return emit({"ok": False, "action": "start", "error": err}, 1)
    _, sha, _ = git(cwd, "rev-parse", "HEAD")
    return emit(
        {"ok": True, "action": "start", "branch": m_branch, "base": a.base, "created": created, "head_sha": sha},
        0,
    )


def cmd_feature_worktree(a: argparse.Namespace) -> int:
    cwd = pathlib.Path(a.project_dir).resolve()
    if not cwd.is_dir():
        return emit({"ok": False, "error": f"project dir not found: {cwd}"}, 2)
    nn = a.feature.zfill(2)
    m_branch = milestone_branch_name(a.milestone)
    if not branch_exists(cwd, m_branch):
        return emit({"ok": False, "action": "feature-worktree",
                     "error": f"milestone branch '{m_branch}' does not exist (run 'start' first)"}, 1)
    slug_suffix = f"-{a.slug.strip()}" if a.slug else ""
    feat_branch = f"feat/{nn}{slug_suffix}"
    if branch_exists(cwd, feat_branch):
        return emit({"ok": False, "action": "feature-worktree",
                     "error": f"feature branch '{feat_branch}' already exists"}, 1)
    wt_path = (
        pathlib.Path(a.worktree_dir).resolve()
        if a.worktree_dir
        else (cwd.parent / f"wt-{nn}").resolve()
    )
    if wt_path.exists():
        return emit({"ok": False, "action": "feature-worktree",
                     "error": f"worktree path already exists: {wt_path}"}, 1)
    rc, _, err = git(cwd, "worktree", "add", str(wt_path), "-b", feat_branch, m_branch)
    if rc != 0:
        return emit({"ok": False, "action": "feature-worktree", "error": err}, 1)
    return emit({
        "ok": True,
        "action": "feature-worktree",
        "feature": nn,
        "branch": feat_branch,
        "base_branch": m_branch,
        "worktree": str(wt_path),
    }, 0)


FEAT_ID_TOKEN_RE = re.compile(r"\b(\d{2}[a-z]?)(?=-|\b)")
PLACEHOLDER_LINE_RE = re.compile(r"^\s*_?(?:none|none\s+yet)\.?\s*_?\s*$", re.I)


def _split_tracker_sections(text: str) -> tuple[str, list[tuple[str, list[str]]]]:
    lines = text.splitlines()
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    cur_head: str | None = None
    cur_body: list[str] = []
    for ln in lines:
        m = re.match(r"^##\s+(.+?)\s*$", ln)
        if m:
            if cur_head is None:
                preamble = cur_body
            else:
                sections.append((cur_head, cur_body))
            cur_head = m.group(1).strip()
            cur_body = []
        else:
            cur_body.append(ln)
    if cur_head is None:
        preamble = cur_body
    else:
        sections.append((cur_head, cur_body))
    return "\n".join(preamble).strip(), sections


def _non_placeholder_lines(lines: list[str]) -> list[str]:
    return [ln for ln in lines if ln.strip() and not PLACEHOLDER_LINE_RE.match(ln.strip())]


def reconcile_tracker_conflict(cwd: pathlib.Path, feat_branch: str, msg: str) -> bool:
    """Resolve ledger-only conflict when two parallel wave branches both updated context/progress-tracker.md."""
    rc1, ours_txt, _ = git(cwd, "show", "HEAD:context/progress-tracker.md")
    rc2, theirs_txt, _ = git(cwd, "show", f"{feat_branch}:context/progress-tracker.md")
    if rc1 != 0 or rc2 != 0 or not ours_txt or not theirs_txt:
        return False

    preamble, ours_secs = _split_tracker_sections(ours_txt)
    _, theirs_secs = _split_tracker_sections(theirs_txt)
    theirs_map = {h: b for h, b in theirs_secs}

    # 1. Union Completed entries across both parallel branches
    ours_comp = _non_placeholder_lines(dict(ours_secs).get("Completed", []))
    theirs_comp = _non_placeholder_lines(theirs_map.get("Completed", []))
    merged_comp: list[str] = []
    completed_ids: set[str] = set()
    seen_lines: set[str] = set()
    for ln in ours_comp + theirs_comp:
        ids = FEAT_ID_TOKEN_RE.findall(ln)
        norm = " ".join(ln.split())
        if ids:
            if all(fid in completed_ids for fid in ids):
                continue
            completed_ids.update(ids)
        elif norm in seen_lines:
            continue
        seen_lines.add(norm)
        merged_comp.append(ln)

    out_chunks: list[str] = [preamble] if preamble else ["# Progress Tracker"]
    for head, body in ours_secs:
        t_body = theirs_map.get(head, [])
        if head == "Completed":
            sec_lines = merged_comp or ["_None yet._"]
        elif head in ("Next Up", "In Progress"):
            kept: list[str] = []
            for ln in _non_placeholder_lines(body):
                ids = FEAT_ID_TOKEN_RE.findall(ln)
                if ids and ids[0] in completed_ids:
                    continue
                kept.append(ln)
            sec_lines = kept or ["_None._"]
        elif head in ("Current State", "Known Issues / Tech Debt", "Session Notes", "Design"):
            merged_u: list[str] = []
            seen_u: set[str] = set()
            for ln in _non_placeholder_lines(body) + _non_placeholder_lines(t_body):
                norm = " ".join(ln.split())
                if norm not in seen_u:
                    seen_u.add(norm)
                    merged_u.append(ln)
            sec_lines = merged_u or (body if any(x.strip() for x in body) else ["_None._"])
        else:
            sec_lines = [ln for ln in body]
            while sec_lines and not sec_lines[0].strip():
                sec_lines.pop(0)
            while sec_lines and not sec_lines[-1].strip():
                sec_lines.pop()
        out_chunks.append(f"## {head}\n\n" + "\n".join(sec_lines))

    tracker_file = cwd / "context" / "progress-tracker.md"
    tracker_file.write_text("\n\n".join(out_chunks) + "\n", encoding="utf-8")
    rc_add, _, _ = git(cwd, "add", "context/progress-tracker.md")
    if rc_add != 0:
        return False
    rc_cm, _, _ = git(cwd, "commit", "-m", msg)
    return rc_cm == 0


def cmd_merge_feature(a: argparse.Namespace) -> int:
    cwd = pathlib.Path(a.project_dir).resolve()
    if not cwd.is_dir():
        return emit({"ok": False, "error": f"project dir not found: {cwd}"}, 2)
    nn = a.feature.zfill(2)
    m_branch = milestone_branch_name(a.milestone)
    feat_branch = a.branch
    wt_path = pathlib.Path(a.worktree).resolve() if a.worktree else None

    if not branch_exists(cwd, m_branch):
        return emit({"ok": False, "action": "merge-feature", "error": f"missing milestone branch '{m_branch}'"}, 1)
    if not branch_exists(cwd, feat_branch):
        return emit({"ok": False, "action": "merge-feature", "error": f"missing feature branch '{feat_branch}'"}, 1)

    if not a.skip_gate:
        gate_dir = wt_path if wt_path and wt_path.is_dir() else cwd
        scope = "defer" if a.defer_review else "feature"
        gate_ok, gate_doc = run_verify_gate(
            gate_dir, nn, expected_branch=feat_branch if wt_path else None, review_scope=scope
        )
        if not gate_ok:
            return emit({
                "ok": False,
                "action": "merge-feature",
                "gate_failed": True,
                "feature": nn,
                "gate_errors": gate_doc.get("errors", []),
                "gate_warnings": gate_doc.get("warnings", []),
            }, 1)

    clean, dirty = is_clean(cwd)
    if not clean:
        return emit({"ok": False, "action": "merge-feature", "error": "project dir is not clean", "dirty": dirty}, 1)

    rc_co, _, err_co = git(cwd, "checkout", m_branch)
    if rc_co != 0:
        return emit({"ok": False, "action": "merge-feature", "error": err_co}, 1)

    msg = f"merge({m_branch}): integrate {feat_branch}"
    rc_m, _, err_m = git(cwd, "merge", "--no-ff", feat_branch, "-m", msg)
    tracker_auto_reconciled = False
    if rc_m != 0:
        _, conflicts_raw, _ = git(cwd, "diff", "--name-only", "--diff-filter=U")
        conflicts = [c.strip().replace("\\", "/") for c in conflicts_raw.splitlines() if c.strip()]
        if conflicts == ["context/progress-tracker.md"] and reconcile_tracker_conflict(cwd, feat_branch, msg):
            tracker_auto_reconciled = True
        else:
            git(cwd, "merge", "--abort")
            return emit({
                "ok": False,
                "action": "merge-feature",
                "conflict": True,
                "milestone_branch": m_branch,
                "feature_branch": feat_branch,
                "conflicting_files": conflicts,
                "error": err_m or "merge conflict (merge aborted cleanly; block card via B4)",
            }, 1)

    _, merge_sha, _ = git(cwd, "rev-parse", "HEAD")
    wt_removed = False
    if wt_path and wt_path.exists():
        rc_rm, _, _ = git(cwd, "worktree", "remove", str(wt_path))
        wt_removed = rc_rm == 0
    rc_del, _, _ = git(cwd, "branch", "-d", feat_branch)
    return emit({
        "ok": True,
        "action": "merge-feature",
        "feature": nn,
        "milestone_branch": m_branch,
        "merged_branch": feat_branch,
        "merge_sha": merge_sha,
        "tracker_auto_reconciled": tracker_auto_reconciled,
        "worktree_removed": wt_removed,
        "feature_branch_deleted": rc_del == 0,
    }, 0)


def read_spec_goal(cwd: pathlib.Path, nn: str) -> tuple[str, str]:
    specs_dir = cwd / "context" / "feature-specs"
    matches = sorted(specs_dir.glob(f"{nn}-*.md")) if specs_dir.is_dir() else []
    if not matches:
        return f"{nn} (spec missing)", ""
    spec = matches[0]
    text = spec.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^##\s+Goal\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    goal = " ".join(m.group(1).strip().split()) if m else ""
    return spec.stem, goal[:160]


def _load_verify_gate_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_selcy_verify_gate", VERIFY_GATE)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_review_summary(cwd: pathlib.Path, nn: str, milestone: str | None = None) -> tuple[str, str]:
    rev_dir = cwd / "context" / ".reviews"
    files = sorted(rev_dir.glob(f"{nn}*.md")) if rev_dir.is_dir() else []
    via_milestone = False
    if not files and rev_dir.is_dir() and milestone:
        m_file = rev_dir / f"milestone-{milestone}.md"
        if m_file.is_file():
            files = [m_file]
            via_milestone = True
    if not files:
        return "none", "n/a"
    vg = _load_verify_gate_module()
    blocks = should = nits = dod_done = dod_open = 0
    for f in files:
        t = f.read_text(encoding="utf-8", errors="replace")
        if vg is not None and hasattr(vg, "count_review_findings"):
            counts = vg.count_review_findings(t)
            blocks += counts["blocks close"]
            should += counts["should fix"]
            nits += counts["nit"]
        else:
            blocks += len(re.findall(r"^\s*(?:[-*]|\d+\.)\s*(?:\*\*)?(?:\[[^\]]+\]\s*)?blocks[- ]close\b", t, re.I | re.M))
            should += len(re.findall(r"^\s*(?:[-*]|\d+\.)\s*(?:\*\*)?(?:\[[^\]]+\]\s*)?should[- ]fix\b", t, re.I | re.M))
            nits += len(re.findall(r"^\s*(?:[-*]|\d+\.)\s*(?:\*\*)?(?:\[[^\]]+\]\s*)?nit\b", t, re.I | re.M))
        dod_done += len(re.findall(r"^\s*[-*]\s*\[(?:x|X|n/a\b[^\]]*)\]", t, re.M))
        dod_open += len(re.findall(r"^\s*[-*]\s*\[\s\]", t, re.M))
    prefix = "milestone: " if via_milestone else ""
    findings = f"{prefix}B:{blocks} S:{should} N:{nits}"
    dod = f"{dod_done}/{dod_done + dod_open}" if (dod_done + dod_open) else "n/a"
    return findings, dod


def build_pr_body(cwd: pathlib.Path, milestone: str, m_branch: str, base: str, features: list[str]) -> str:
    _, commit_count, _ = git(cwd, "rev-list", "--count", f"{base}..{m_branch}")
    _, diffstat, _ = git(cwd, "diff", "--stat", f"{base}...{m_branch}")

    rows = []
    for nn in features:
        name, goal = read_spec_goal(cwd, nn)
        rc_tag, _, _ = git(cwd, "rev-parse", "--verify", f"refs/tags/feat-{nn}")
        tag = f"`feat-{nn}`" if rc_tag == 0 else "missing"
        findings, dod = read_review_summary(cwd, nn, milestone=milestone)
        rows.append(f"| `{name}` | {goal or '—'} | {tag} | {findings} | {dod} |")

    debt_path = cwd / "context" / "debt.md"
    open_debt = 0
    if debt_path.is_file():
        open_debt = len(re.findall(r"status:\s*open\b", debt_path.read_text(encoding="utf-8", errors="replace"), re.I))

    lines = [
        f"# Milestone `{milestone}` → `{base}`",
        "",
        f"- **Integration branch:** `{m_branch}` ({commit_count or '0'} commits ahead of `{base}`)",
        f"- **Included features:** {', '.join(f'`{f}`' for f in features) if features else 'none listed'}",
        f"- **Open debt rows (`context/debt.md`):** {open_debt}",
        "",
        "## Features & Gate Evidence",
        "",
        "| Feature | Goal | Tag | Review (B/S/N) | DoD |",
        "| --- | --- | --- | --- | --- |",
        *(rows or ["| _(none listed)_ | — | — | — | — |"]),
        "",
        "## Diff Summary",
        "",
        "```text",
        diffstat or "(no diff)",
        "```",
        "",
        "## Human Review Checklist (Final Brake Before Merging to Main)",
        "",
        "- [ ] Walked the running app against the milestone's user flows and specs",
        "- [ ] Checked auth, authorization, and data/migration changes (if any)",
        "- [ ] Confirmed rollback path and open debt items are acceptable for merge",
        "- [ ] Ready to merge into `" + base + "`",
        "",
    ]
    return "\n".join(lines)


def cmd_finish(a: argparse.Namespace) -> int:
    cwd = pathlib.Path(a.project_dir).resolve()
    if not cwd.is_dir():
        return emit({"ok": False, "error": f"project dir not found: {cwd}"}, 2)
    m_branch = milestone_branch_name(a.milestone)
    clean_slug = m_branch[len("milestone/"):]

    if not branch_exists(cwd, m_branch):
        return emit({"ok": False, "action": "finish", "error": f"missing milestone branch '{m_branch}'"}, 1)
    if not branch_exists(cwd, a.base):
        return emit({"ok": False, "action": "finish", "error": f"missing base branch '{a.base}'"}, 1)

    clean, dirty = is_clean(cwd)
    if not clean:
        return emit({"ok": False, "action": "finish", "error": "working tree is not clean", "dirty": dirty}, 1)

    rc_co, _, err_co = git(cwd, "checkout", m_branch)
    if rc_co != 0:
        return emit({"ok": False, "action": "finish", "error": err_co}, 1)

    _, ahead_raw, _ = git(cwd, "rev-list", "--count", f"{a.base}..{m_branch}")
    ahead = int(ahead_raw or "0")
    if ahead == 0:
        return emit({"ok": False, "action": "finish",
                     "error": f"'{m_branch}' has 0 commits ahead of '{a.base}'"}, 1)

    features = [f.strip().zfill(2) for f in (a.features or "").split(",") if f.strip()]
    gate_failures = []
    if not a.skip_gate and features:
        for nn in features:
            ok_g, doc_g = run_verify_gate(
                cwd, nn, expected_branch=m_branch, review_scope="milestone", milestone=clean_slug,
                allow_same_model_review=bool(getattr(a, "allow_same_model_review", False)),
            )
            if not ok_g:
                gate_failures.append({"feature": nn, "errors": doc_g.get("errors", [])})
    if gate_failures:
        return emit({"ok": False, "action": "finish", "gate_failed": True, "gate_failures": gate_failures}, 1)

    pr_title = a.title or f"milestone({clean_slug}): integrate {len(features)} feature(s)"
    pr_body = build_pr_body(cwd, clean_slug, m_branch, a.base, features)

    body_path: str | None = None
    if a.body_file:
        bp = pathlib.Path(a.body_file).resolve()
        bp.parent.mkdir(parents=True, exist_ok=True)
        bp.write_text(pr_body, encoding="utf-8")
        body_path = str(bp)

    tag_name: str | None = None
    if a.tag:
        candidate = f"milestone-{clean_slug}"
        rc_ex, _, _ = git(cwd, "rev-parse", "--verify", f"refs/tags/{candidate}")
        if rc_ex != 0:
            rc_t, _, err_t = git(cwd, "tag", "-a", candidate, "-m", pr_title)
            if rc_t != 0:
                return emit({"ok": False, "action": "finish", "error": f"tag failed: {err_t}"}, 1)
        tag_name = candidate

    rc_rem, remote_url, _ = git(cwd, "remote", "get-url", "origin")
    has_remote = rc_rem == 0 and bool(remote_url)
    pr_url: str | None = None

    if a.open_pr:
        if not has_remote:
            return emit({"ok": False, "action": "finish", "local_only": True,
                         "error": "no 'origin' remote configured; cannot open PR (use without --open-pr for local-only)"}, 1)
        gh = shutil.which("gh")
        if not gh:
            return emit({"ok": False, "action": "finish", "error": "'gh' CLI not found on PATH"}, 127)
        rc_push, _, err_push = git(cwd, "push", "-u", "origin", m_branch)
        if rc_push != 0:
            return emit({"ok": False, "action": "finish", "error": f"git push failed: {err_push}"}, 1)
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
            tf.write(pr_body)
            tmp_body = tf.name
        try:
            pr_cmd = [gh, "pr", "create", "--base", a.base, "--head", m_branch,
                      "--title", pr_title, "--body-file", tmp_body]
            if a.draft:
                pr_cmd.append("--draft")
            p_pr = subprocess.run(pr_cmd, cwd=cwd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60)
            if p_pr.returncode != 0:
                return emit({"ok": False, "action": "finish", "error": f"gh pr create failed: {p_pr.stderr.strip()}"}, 1)
            pr_url = p_pr.stdout.strip().splitlines()[-1] if p_pr.stdout.strip() else None
        finally:
            pathlib.Path(tmp_body).unlink(missing_ok=True)

    missing_tags: list[str] = []
    for nn in features:
        rc_t1, _, _ = git(cwd, "rev-parse", "--verify", f"refs/tags/feat-{nn}")
        rc_t2, _, _ = git(cwd, "rev-parse", "--verify", f"refs/tags/cp{nn}")
        if rc_t1 != 0 and rc_t2 != 0:
            missing_tags.append(nn)
    finish_warnings: list[str] = []
    if missing_tags:
        finish_warnings.append(
            "Missing git tag(s) for feature(s): " + ", ".join(f"feat-{nn}" for nn in missing_tags)
        )

    return emit({
        "ok": True,
        "action": "finish",
        "milestone": clean_slug,
        "milestone_branch": m_branch,
        "base": a.base,
        "commits_ahead": ahead,
        "features": features,
        "missing_feature_tags": missing_tags,
        "warnings": finish_warnings,
        "tag": tag_name,
        "local_only": not has_remote,
        "pr_title": pr_title,
        "pr_url": pr_url,
        "body_file": body_path,
        "pr_body": pr_body,
        "next_step": (
            f"Human review required on {pr_url}; never auto-merge into {a.base}."
            if pr_url
            else (
                f"Push and open PR: git push -u origin {m_branch} && gh pr create --base {a.base} --head {m_branch}"
                if has_remote
                else f"Local-only milestone ready on '{m_branch}'. Review diff against '{a.base}', then merge manually."
            )
        ),
    }, 0)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    p_start = sub.add_parser("start", help="Create or switch to milestone/<slug> from base")
    p_start.add_argument("--project-dir", required=True)
    p_start.add_argument("--milestone", required=True)
    p_start.add_argument("--base", default="main")
    p_start.set_defaults(func=cmd_start)

    p_wt = sub.add_parser("feature-worktree", help="Create isolated worktree + feat/<NN> branch from milestone")
    p_wt.add_argument("--project-dir", required=True)
    p_wt.add_argument("--milestone", required=True)
    p_wt.add_argument("--feature", required=True)
    p_wt.add_argument("--slug", default="")
    p_wt.add_argument("--worktree-dir")
    p_wt.set_defaults(func=cmd_feature_worktree)

    p_mg = sub.add_parser("merge-feature", help="Gate-verify and --no-ff merge feat branch into milestone")
    p_mg.add_argument("--project-dir", required=True)
    p_mg.add_argument("--milestone", required=True)
    p_mg.add_argument("--feature", required=True)
    p_mg.add_argument("--branch", required=True)
    p_mg.add_argument("--worktree")
    p_mg.add_argument(
        "--defer-review",
        action="store_true",
        help="Run fast 0-token mechanical gates per feature and enforce DoD review once at milestone finish",
    )
    p_mg.add_argument("--skip-gate", action="store_true")
    p_mg.set_defaults(func=cmd_merge_feature)

    p_fin = sub.add_parser("finish", help="Verify milestone features, render PR summary, optionally tag/open PR")
    p_fin.add_argument("--project-dir", required=True)
    p_fin.add_argument("--milestone", required=True)
    p_fin.add_argument("--features", default="", help="Comma-separated 2-digit feature IDs, e.g. 01,02,03")
    p_fin.add_argument("--base", default="main")
    p_fin.add_argument("--title")
    p_fin.add_argument("--body-file")
    p_fin.add_argument("--tag", action="store_true")
    p_fin.add_argument("--open-pr", action="store_true")
    p_fin.add_argument("--draft", action="store_true")
    p_fin.add_argument(
        "--allow-same-model-review",
        action="store_true",
        help="Explicitly allow Reviewer-Model == build model during milestone DoD verification",
    )
    p_fin.add_argument("--skip-gate", action="store_true")
    p_fin.set_defaults(func=cmd_finish)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
