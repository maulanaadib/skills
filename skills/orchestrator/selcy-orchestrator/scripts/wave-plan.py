#!/usr/bin/env python3
"""Deterministic DAG wave planner for SELCy milestones and atomic issue specs.

Parses context/feature-specs/<NN[a-z]>-<slug>.md (`## Depends-On` / `## Dependencies`,
`## Touches`, and `## Context Needed`), detects dependency cycles and overlapping
touched file/directory paths, and emits an overlap-safe parallel execution plan
for worktree/subagent wave workers. Zero LLM calls, Python 3 stdlib only.

Usage:
    wave-plan.py <project-dir> [--concurrency 2] [--pending-only] [--milestone m1-slug]

Exit codes:
    0 = valid DAG wave plan emitted as JSON
    1 = dependency cycle or invalid spec reference
    2 = missing project-dir or context/feature-specs/
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

SPEC_NAME_RE = re.compile(r"^(\d{2}[a-z]?)-(.+)\.md$")
SPEC_ID_RE = re.compile(r"\b(\d{2}[a-z]?)(?:-[a-z0-9][a-z0-9._-]*)?\b", re.I)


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


EMPTY_DESIGN_REF_LINE_RE = re.compile(
    r"^(?:none|n/?a|not\s+applicable)\.?(?:\s*(?:\([^)]*\)|[—–:-]\s*.*))?$",
    re.I,
)


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()


def is_empty_design_reference(body: str) -> bool:
    cleaned = strip_html_comments(body).strip()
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


def parse_completed_ids(project_dir: pathlib.Path) -> set[str]:
    tracker = project_dir / "context" / "progress-tracker.md"
    if not tracker.is_file():
        return set()
    sections = parse_sections(tracker.read_text(encoding="utf-8", errors="replace"))
    body = sections.get("completed", "")
    found = set(re.findall(r"`(\d{2}[a-z]?)-[A-Za-z0-9._-]+`", body))
    found.update(re.findall(r"^\s*[-*]\s*(?:feature\s+|issue\s+)?(\d{2}[a-z]?)\b(?![-:]\d)", body, re.M | re.I))
    return {x.lower() for x in found}


def parse_list_paths(body: str) -> list[str]:
    clean = strip_html_comments(body)
    if not clean or clean.lower() in ("none", "none.", "n/a"):
        return []
    paths: list[str] = []
    for line in clean.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        backticked = re.findall(r"`([^`]+)`", line)
        if backticked:
            for item in backticked:
                norm = normalize_path(item)
                if norm:
                    paths.append(norm)
            continue
        stripped = re.sub(r"^[-*]\s*", "", line).split("—")[0].split(" - ")[0].strip()
        if stripped and stripped.lower() not in ("none", "none.", "n/a"):
            for tok in re.split(r"[,\s]+", stripped):
                norm = normalize_path(tok)
                if norm and ("/" in norm or "." in norm):
                    paths.append(norm)
    return sorted(set(paths))


def normalize_path(raw: str) -> str:
    p = raw.strip().replace("\\", "/").lstrip("./")
    p = re.sub(r"\*+$", "", p)
    return p.strip()


def paths_overlap(a: list[str], b: list[str]) -> list[str]:
    """Return overlapping files/directory prefixes between two Touches lists."""
    collisions: list[str] = []
    for pa in a:
        da = pa.rstrip("/")
        for pb in b:
            db = pb.rstrip("/")
            if not da or not db:
                continue
            if da == db or da.startswith(db + "/") or db.startswith(da + "/"):
                collisions.append(f"{pa} <-> {pb}")
    return sorted(set(collisions))


def parse_depends_on(sections: dict[str, str], known_ids: set[str], self_id: str) -> list[str]:
    raw = strip_html_comments(sections.get("depends-on") or sections.get("dependencies") or "")
    if not raw or raw.lower() in ("none", "none.", "- none"):
        return []
    deps: list[str] = []
    for m in SPEC_ID_RE.finditer(raw):
        cand = m.group(1).lower()
        if cand in known_ids and cand != self_id:
            deps.append(cand)
    return sorted(set(deps))


def build_wave_plan(
    project_dir: pathlib.Path,
    *,
    concurrency: int = 2,
    pending_only: bool = False,
    milestone: str | None = None,
) -> tuple[int, dict]:
    specs_dir = project_dir / "context" / "feature-specs"
    if not specs_dir.is_dir():
        return 2, {"ok": False, "error": f"missing directory: {specs_dir}"}

    spec_files = sorted(p for p in specs_dir.glob("*.md") if SPEC_NAME_RE.match(p.name))
    if not spec_files:
        return 2, {"ok": False, "error": f"no numbered specs under {specs_dir}"}

    completed = parse_completed_ids(project_dir)
    raw_specs: dict[str, dict] = {}
    for sp in spec_files:
        m = SPEC_NAME_RE.match(sp.name)
        assert m
        sid, slug = m.group(1).lower(), m.group(2)
        sections = parse_sections(sp.read_text(encoding="utf-8", errors="replace"))
        raw_specs[sid] = {
            "id": sid,
            "slug": slug,
            "file": sp.relative_to(project_dir).as_posix(),
            "sections": sections,
            "completed": sid in completed,
        }

    known_ids = set(raw_specs)
    issues: dict[str, dict] = {}
    for sid, item in raw_specs.items():
        secs = item["sections"]
        deps = parse_depends_on(secs, known_ids, sid)
        touches = parse_list_paths(secs.get("touches", ""))
        ctx_needed = parse_list_paths(secs.get("context needed", ""))
        design_ref_body = secs.get("design reference", "")
        needs_design = not is_empty_design_reference(design_ref_body)
        issues[sid] = {
            "id": sid,
            "slug": item["slug"],
            "file": item["file"],
            "branch": f"feat/{sid}-{item['slug']}",
            "worktree": f"../wt-{sid}",
            "completed": item["completed"],
            "needs_design": needs_design,
            "depends_on": deps,
            "touches": touches,
            "context_needed": ctx_needed,
        }

    # Filter pending set if requested (completed deps are satisfied immediately)
    remaining = {
        sid for sid, it in issues.items() if (not pending_only or not it["completed"])
    }
    satisfied = set(known_ids) - remaining

    waves: list[dict] = []
    serialized_overlaps: list[dict] = []
    wave_num = 0

    while remaining:
        frontier = sorted(
            sid for sid in remaining if all(dep in satisfied for dep in issues[sid]["depends_on"])
        )
        if not frontier:
            cycle_nodes = sorted(remaining)
            return 1, {
                "ok": False,
                "error": "Dependency cycle or unsatisfiable Depends-On detected",
                "cycle_candidates": cycle_nodes,
                "issues": [issues[k] for k in sorted(issues)],
            }

        # Pack frontier into non-overlapping parallel wave slices capped at concurrency
        pending_frontier = list(frontier)
        while pending_frontier:
            wave_num += 1
            chosen: list[str] = []
            deferred: list[str] = []
            for sid in pending_frontier:
                if len(chosen) >= max(1, concurrency):
                    deferred.append(sid)
                    continue
                overlap_hit = None
                for other in chosen:
                    cols = paths_overlap(issues[sid]["touches"], issues[other]["touches"])
                    if cols:
                        overlap_hit = {"issue_a": other, "issue_b": sid, "paths": cols}
                        break
                if overlap_hit:
                    serialized_overlaps.append(overlap_hit)
                    deferred.append(sid)
                else:
                    chosen.append(sid)

            waves.append({
                "wave": wave_num,
                "parallel": len(chosen) > 1,
                "issues": [issues[c] for c in chosen],
            })
            for c in chosen:
                remaining.discard(c)
                satisfied.add(c)
            pending_frontier = deferred
            # Re-evaluate frontier after each wave merges so newly unlocked items can enter next wave
            break

    return 0, {
        "ok": True,
        "project_dir": str(project_dir),
        "milestone": milestone,
        "concurrency": max(1, concurrency),
        "pending_only": pending_only,
        "total_issues": len(issues),
        "scheduled_issues": sum(len(w["issues"]) for w in waves),
        "wave_count": len(waves),
        "parallel_waves": sum(1 for w in waves if w["parallel"]),
        "serialized_overlaps": serialized_overlaps,
        "waves": waves,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", help="Path to the SELCy project root")
    ap.add_argument("--concurrency", type=int, default=2, help="Max parallel issue workers per wave (default: 2)")
    ap.add_argument("--pending-only", action="store_true", help="Exclude features already under ## Completed")
    ap.add_argument("--milestone", help="Optional milestone slug metadata")
    args = ap.parse_args()

    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"project dir not found: {project_dir}"}))
        return 2

    rc, payload = build_wave_plan(
        project_dir,
        concurrency=args.concurrency,
        pending_only=args.pending_only,
        milestone=args.milestone,
    )
    print(json.dumps(payload, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
