#!/usr/bin/env python3
"""Mechanical verification gates for the SELCy loop (bootstrap, pre-build, post-build).

Replaces prose-only gate checks with deterministic filesystem and git checks:
  - bootstrap:  progress-tracker.md structure, Context Bundle State manifest vs disk,
                git repository + seed-commit baseline check (or explicit --no-git
                degraded mode).
  - pre-build:  bootstrap checks + seed-commit baseline check + feature spec existence
                (2-digit NN join key), no _stale:_ marker blocking feature NN, recorded
                build model in ## Models, and Design Reference pre-spawn artifacts when
                required (including upfront-all cadence & design approval).
  - post-build: bootstrap checks + feature NN recorded in Completed, clean git
                working tree & claimed commit/feat-NN tag verification (catches
                hallucinated commits), context/ contract-drift & anti-wipe deletion
                check (catches builder-forged edits or deleted AGENTS.md, context/,
                design/, or docs/prd.md files), docs/CHECK.md compliance note when
                -ref.html exists, the Definition of Done checklist answered in the
                review, and artifact counts (review findings, open/resolved debt rows).

Exits 0 when all checks pass, 1 on any gate failure, 2 on bad CLI arguments.
Machine-readable JSON is printed to stdout; diagnostics go to stderr.

Usage:
    python3 scripts/verify-gate.py <project-dir> --mode bootstrap
    python3 scripts/verify-gate.py <project-dir> --mode pre-build --feature 04
    python3 scripts/verify-gate.py <project-dir> --mode post-build --feature 04 [--claimed-commit <sha>]
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

REQUIRED_TRACKER_SECTIONS = [
    "Current Phase",
    "Current Goal",
    "Completed",
    "In Progress",
    "Next Up",
    "Open Questions",
    "Architecture Decisions",
    "Session Notes",
    "Context Bundle State",
]

# Format: _`context/error-handling.md` — exists — `/selcy-sdd`_
MANIFEST_ROW_RE = re.compile(
    r"`([^`]+)`\s*(?:—|--|-)\s*(exists|will appear when used|ada|akan muncul saat dipakai)\s*(?:—|--|-)\s*(.+?)(?:_|\s*$)",
    re.IGNORECASE,
)

TIMESTAMP_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?\b")
PORCELAIN_LINE_RE = re.compile(r"^\s*([MADRCU?!]{1,2})\s+(.+)$")

PROTECTED_EXACT = {"AGENTS.md", "docs/prd.md"}
PROTECTED_PREFIXES = ("context/", "design/")
DELETION_EXEMPT = {"context/.orchestrator-state.json"}
DELETION_EXEMPT_PREFIXES = ("context/status/",)
GLOBAL_CONTEXT_FILE_RE = re.compile(
    r"(?:context/)?(architecture-context|architecture-standards|security-standards|"
    r"error-handling|testing-standards|data-model|ui-context|code-standards|"
    r"ai-workflow-rules|product-context|project-overview|glossary)\.md",
    re.IGNORECASE,
)
STALE_CLEARED_RE = re.compile(r"\[(synced|resolved|cleared)\b", re.IGNORECASE)


def is_protected_path(rel_path: str, project_dir: pathlib.Path) -> bool:
    norm = rel_path.replace("\\", "/").strip().strip('"')
    if norm in DELETION_EXEMPT or any(norm.startswith(p) for p in DELETION_EXEMPT_PREFIXES):
        return False
    # Legacy one-time migration: context/AGENTS.md moved to root AGENTS.md
    if norm == "context/AGENTS.md" and (project_dir / "AGENTS.md").is_file():
        return False
    return norm in PROTECTED_EXACT or any(norm.startswith(p) for p in PROTECTED_PREFIXES)


def check_seed_commit_baseline(
    project_dir: pathlib.Path,
    mode: str,
    nn: str | None,
    errors: list[str],
) -> None:
    """Enforce that SELCy contract files are committed in git HEAD before scaffolding/building."""
    rc_head, _ = run_git(project_dir, "rev-parse", "--verify", "HEAD")
    if rc_head != 0:
        errors.append(
            "Seed commit gate: git repository has no commits yet — commit AGENTS.md and context/ "
            "(e.g. 'chore: seed SELCy context bundle') before running 00-project-setup or any build"
        )
        return

    rc_tr, tracked_tr = run_git(
        project_dir, "-c", "core.quotepath=false",
        "ls-tree", "--name-only", "HEAD", "--", "context/progress-tracker.md",
    )
    if rc_tr != 0 or not tracked_tr.strip():
        errors.append(
            "Seed commit gate: context/progress-tracker.md is not committed in git HEAD yet — "
            "commit AGENTS.md and context/ ('chore: seed SELCy context bundle') before scaffolding or building"
        )

    if (project_dir / "AGENTS.md").is_file():
        rc_ag, tracked_ag = run_git(
            project_dir, "-c", "core.quotepath=false",
            "ls-tree", "--name-only", "HEAD", "--", "AGENTS.md",
        )
        if rc_ag != 0 or not tracked_ag.strip():
            errors.append(
                "Seed commit gate: root AGENTS.md exists on disk but is not committed in git HEAD yet — "
                "commit AGENTS.md alongside context/ before running 00-project-setup"
            )

    # At bootstrap or right before 00-project-setup, every generated contract/spec/PRD on disk
    # must already live in git HEAD so destructive framework initializers cannot permanently wipe them.
    if mode == "bootstrap" or nn == "00":
        rc_ctx, tracked_ctx_out = run_git(
            project_dir, "-c", "core.quotepath=false",
            "ls-tree", "-r", "--name-only", "HEAD", "--", "context",
        )
        tracked_ctx = {
            ln.replace("\\", "/").strip()
            for ln in tracked_ctx_out.splitlines()
            if ln.strip()
        } if rc_ctx == 0 else set()
        untracked_contracts: list[str] = []
        ctx_dir = project_dir / "context"
        if ctx_dir.is_dir():
            for f in sorted(ctx_dir.rglob("*.md")):
                rel = f.relative_to(project_dir).as_posix()
                if (
                    rel == "context/.sdd-state.md"
                    or rel.startswith("context/.reviews/")
                    or rel.startswith("context/status/")
                ):
                    continue
                if rel not in tracked_ctx:
                    untracked_contracts.append(rel)
        if (project_dir / "docs" / "prd.md").is_file():
            rc_prd, tracked_prd = run_git(
                project_dir, "-c", "core.quotepath=false",
                "ls-tree", "--name-only", "HEAD", "--", "docs/prd.md",
            )
            if rc_prd != 0 or not tracked_prd.strip():
                untracked_contracts.append("docs/prd.md")
        if untracked_contracts:
            preview = ", ".join(untracked_contracts[:6])
            more = f" (+{len(untracked_contracts) - 6} more)" if len(untracked_contracts) > 6 else ""
            errors.append(
                f"Seed commit gate: uncommitted SELCy contract file(s) not yet in git HEAD ({preview}{more}) — "
                "commit them as 'chore: seed SELCy context bundle' before running 00-project-setup"
            )


def check_committed_contract_deletions(
    project_dir: pathlib.Path,
    nn: str,
    claimed_commit: str | None,
    errors: list[str],
) -> None:
    """Reject any build commit that deleted protected SELCy contract, design, or PRD files."""
    rev_specs: list[str] = []

    rc_p, _ = run_git(project_dir, "rev-parse", "--verify", "HEAD~1")
    if rc_p == 0:
        rev_specs.append("HEAD~1..HEAD")

    if claimed_commit:
        rc_cp, _ = run_git(project_dir, "rev-parse", "--verify", f"{claimed_commit}~1")
        if rc_cp == 0:
            rev_specs.append(f"{claimed_commit}~1..{claimed_commit}")

    rc_br, cur_branch = run_git(project_dir, "rev-parse", "--abbrev-ref", "HEAD")
    if rc_br == 0 and cur_branch not in ("main", "master", "HEAD"):
        for base_ref in ("main", "master"):
            rc_mb, mb = run_git(project_dir, "merge-base", base_ref, "HEAD")
            if rc_mb == 0 and mb.strip():
                rev_specs.append(f"{mb.strip()}..HEAD")
                break

    # For 00-project-setup (highest scaffold-wipe risk), scan full history up to HEAD
    # so files added in a seed commit after an initial README/partial commit and then wiped
    # in an earlier setup commit are still caught unless restored by HEAD.
    if nn == "00":
        rc_head, _ = run_git(project_dir, "rev-parse", "--verify", "HEAD")
        if rc_head == 0:
            rev_specs.append("HEAD")

    rc_ls, head_tracked_out = run_git(
        project_dir,
        "-c", "core.quotepath=false",
        "ls-tree", "-r", "--name-only", "HEAD",
        "--", "AGENTS.md", "context", "design", "docs/prd.md",
    )
    tracked_in_head = {
        ln.replace("\\", "/").strip().strip('"')
        for ln in head_tracked_out.splitlines()
        if ln.strip()
    } if rc_ls == 0 else set()

    deleted_paths: set[str] = set()
    seen_specs: set[str] = set()
    for rev_spec in rev_specs:
        if rev_spec in seen_specs:
            continue
        seen_specs.add(rev_spec)
        rc_d, log_out = run_git(
            project_dir,
            "-c", "core.quotepath=false",
            "log",
            "--diff-filter=D",
            "--name-only",
            "--pretty=format:",
            rev_spec,
            "--",
            "AGENTS.md",
            "context",
            "design",
            "docs/prd.md",
        )
        if rc_d != 0 or not log_out:
            continue
        for ln in log_out.splitlines():
            p = ln.replace("\\", "/").strip().strip('"')
            if p and p not in tracked_in_head and is_protected_path(p, project_dir):
                deleted_paths.add(p)

    if deleted_paths:
        ordered = sorted(deleted_paths)
        preview = ", ".join(ordered[:8])
        more = f" (+{len(ordered) - 8} more)" if len(ordered) > 8 else ""
        errors.append(
            f"Contract anti-wipe gate: commit history deleted protected SELCy file(s): {preview}{more} — "
            "restore from git and never wipe AGENTS.md, context/, design/, or docs/prd.md during scaffolding or builds"
        )


def check_committed_context_modifications(
    project_dir: pathlib.Path,
    spec_path: pathlib.Path | None,
    nn: str,
    claimed_commit: str | None,
    warnings: list[str],
    milestone: str | None = None,
) -> None:
    """Warn when committed edits touch standing context/ files outside ## Touches / ## Blast Radius."""
    rev_specs: list[str] = []
    rc_br, cur_branch = run_git(project_dir, "rev-parse", "--abbrev-ref", "HEAD")
    rc_hd, head_sha = run_git(project_dir, "rev-parse", "HEAD")
    if (
        rc_br == 0
        and cur_branch not in ("main", "master", "HEAD")
        and not cur_branch.startswith("milestone/")
    ):
        base_candidates: list[str] = []
        if milestone:
            ms_branch = f"milestone/{milestone}"
            rc_ms, _ = run_git(project_dir, "rev-parse", "--verify", f"refs/heads/{ms_branch}")
            if rc_ms == 0:
                base_candidates.append(ms_branch)
        base_candidates.extend(("main", "master"))
        for base_ref in base_candidates:
            rc_mb, mb = run_git(project_dir, "merge-base", base_ref, "HEAD")
            if rc_mb == 0 and mb.strip() and (rc_hd != 0 or mb.strip() != head_sha.strip()):
                rev_specs.append(f"{mb.strip()}..HEAD")
                break
    if not rev_specs:
        rc_p, _ = run_git(project_dir, "rev-parse", "--verify", "HEAD~1")
        if rc_p == 0:
            rev_specs.append("HEAD~1..HEAD")
    if claimed_commit:
        rc_cp, _ = run_git(project_dir, "rev-parse", "--verify", f"{claimed_commit}~1")
        if rc_cp == 0:
            rev_specs.append(f"{claimed_commit}~1..{claimed_commit}")

    spec_sections = (
        parse_sections(spec_path.read_text(encoding="utf-8", errors="replace"))
        if spec_path and spec_path.is_file()
        else {}
    )
    auth_blob = (
        spec_sections.get("Touches", "") + "\n" + spec_sections.get("Blast Radius", "")
    ).replace("\\", "/").lower()

    exempt_exact = {
        "context/progress-tracker.md",
        "context/.orchestrator-state.json",
        "context/.sdd-state.md",
        "context/debt.md",
        "context/debug-log.md",
    }
    exempt_prefixes = ("context/.reviews/", "context/status/", f"context/feature-specs/{nn}-")

    flagged: set[str] = set()
    seen: set[str] = set()
    for rev_spec in rev_specs:
        if rev_spec in seen:
            continue
        seen.add(rev_spec)
        rc_d, out = run_git(
            project_dir, "-c", "core.quotepath=false",
            "diff", "--name-status", rev_spec, "--", "context",
        )
        if rc_d != 0 or not out:
            continue
        for ln in out.splitlines():
            parts = ln.split("\t")
            if len(parts) < 2:
                continue
            status = parts[0].strip()
            if status.startswith("A"):
                continue
            for raw_p in parts[1:]:
                rel = raw_p.replace("\\", "/").strip().strip('"')
                if not rel or rel in exempt_exact or any(rel.startswith(px) for px in exempt_prefixes):
                    continue
                base_name = pathlib.PurePosixPath(rel).name.lower()
                if rel.lower() in auth_blob or (rel.startswith("context/") and base_name in auth_blob):
                    continue
                flagged.add(rel)

    if flagged:
        ordered = sorted(flagged)
        preview = ", ".join(ordered[:6])
        more = f" (+{len(ordered) - 6} more)" if len(ordered) > 6 else ""
        warnings.append(
            f"Committed context/ contract change outside ## Touches / ## Blast Radius: {preview}{more} "
            "— confirm edit was authorized or record it in the spec"
        )


def parse_touches_paths(spec_path: pathlib.Path) -> list[str]:
    sections = parse_sections(spec_path.read_text(encoding="utf-8", errors="replace"))
    body = re.sub(r"<!--.*?-->", "", sections.get("Touches", ""), flags=re.S).strip()
    if not body or body.lower() in ("none", "none.", "n/a"):
        return []
    paths: list[str] = []
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        bt = re.findall(r"`([^`]+)`", s)
        candidates = bt if bt else re.split(r"[,\s]+", re.sub(r"^[-*]\s*", "", s).split("—")[0].split(" - ")[0].strip())
        for tok in candidates:
            norm = tok.strip().replace("\\", "/").lstrip("./")
            norm = re.sub(r"\*+$", "", norm).strip()
            if norm and ("/" in norm or "." in norm):
                paths.append(norm)
    return sorted(set(paths))


def check_spec_branch_slug(spec_path: pathlib.Path, nn: str, warnings: list[str]) -> None:
    """Warn when '## Commit and Push' names a feat/<NN>-... branch whose slug differs from the spec filename."""
    m_spec = re.match(r"^\d{2}[a-z]?-(.+)$", spec_path.stem, re.IGNORECASE)
    if not m_spec:
        return
    expected_slug = m_spec.group(1).lower()
    sections = parse_sections(spec_path.read_text(encoding="utf-8", errors="replace"))
    commit_sec = sections.get("Commit and Push", "")
    if not commit_sec or "local-only" in commit_sec.lower():
        return
    seen: set[str] = set()
    for m_br in re.finditer(rf"\bfeat/{re.escape(nn)}-([a-z0-9][a-z0-9-]*)", commit_sec, re.IGNORECASE):
        branch_slug = m_br.group(1).lower()
        if branch_slug != expected_slug and branch_slug not in seen:
            seen.add(branch_slug)
            warnings.append(
                f"Branch-slug check: {spec_path.name} '## Commit and Push' names 'feat/{nn}-{branch_slug}' "
                f"which differs from spec-derived 'feat/{nn}-{expected_slug}' — align the branch slug to avoid worktree/merge mismatch"
            )


def run_git(project_dir: pathlib.Path, *args: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(project_dir), *args],
            capture_output=True,
            text=True,
        )
        return proc.returncode, proc.stdout.strip()
    except FileNotFoundError:
        return 127, ""


def parse_sections(markdown_text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    order: list[str] = []
    current: str | None = None
    buf: list[str] = []
    for line in markdown_text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current = m.group(1)
            order.append(current)
            buf = []
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    sections["__order__"] = "\n".join(order)
    return sections


def check_tracker_and_manifest(
    project_dir: pathlib.Path, errors: list[str], warnings: list[str]
) -> dict[str, str]:
    tracker_path = project_dir / "context" / "progress-tracker.md"
    if not tracker_path.is_file():
        errors.append("Missing context/progress-tracker.md")
        return {}

    text = tracker_path.read_text(encoding="utf-8", errors="replace")
    sections = parse_sections(text)
    present_order = [s for s in sections.get("__order__", "").splitlines() if s]

    # Verify required sections exist and appear in canonical relative order.
    last_idx = -1
    for req in REQUIRED_TRACKER_SECTIONS:
        if req not in present_order:
            errors.append(f"progress-tracker.md missing required section: '## {req}'")
            continue
        idx = present_order.index(req)
        if idx < last_idx:
            errors.append(
                f"progress-tracker.md section '## {req}' appears out of canonical order"
            )
        last_idx = idx

    manifest_body = sections.get("Context Bundle State", "")
    parsed_rows = 0
    for line in manifest_body.splitlines():
        m = MANIFEST_ROW_RE.search(line)
        if not m:
            continue
        parsed_rows += 1
        rel_path, raw_status, writer = m.group(1).strip(), m.group(2).lower(), m.group(3)
        target = project_dir / rel_path
        is_informational = "archived" in writer.lower() or "arsip" in writer.lower()

        if raw_status in ("exists", "ada"):
            if not target.exists():
                if is_informational:
                    warnings.append(
                        f"Informational manifest entry '{rel_path}' marked exists but is absent on disk"
                    )
                else:
                    errors.append(
                        f"Manifest mismatch: '{rel_path}' claims exists, but is missing on disk"
                    )
            elif target.is_file() and target.stat().st_size == 0:
                errors.append(
                    f"Manifest mismatch: '{rel_path}' claims exists, but file is empty"
                )
        elif raw_status in ("will appear when used", "akan muncul saat dipakai"):
            if target.exists():
                warnings.append(
                    f"Manifest drift: '{rel_path}' still says 'will appear when used' but now exists on disk"
                )

    if "Context Bundle State" in present_order and parsed_rows == 0:
        warnings.append(
            "progress-tracker.md has '## Context Bundle State' but zero parseable manifest entries"
        )

    return sections


def find_feature_spec(project_dir: pathlib.Path, nn: str) -> pathlib.Path | None:
    specs_dir = project_dir / "context" / "feature-specs"
    if not specs_dir.is_dir():
        return None
    matches = sorted(specs_dir.glob(f"{nn}-*.md"))
    return matches[0] if matches else None


EMPTY_DESIGN_REF_LINE_RE = re.compile(
    r"^(?:none|n/?a|not\s+applicable)\.?(?:\s*(?:\([^)]*\)|[—–:-]\s*.*))?$",
    re.I,
)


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
    if "Design Reference" not in sections:
        return False
    return not is_empty_design_reference(sections["Design Reference"])


DESIGN_CADENCE_RE = re.compile(
    r"(?:^|\*\*|\b)design\s+cadence(?:\*\*)?\s*:\s*`?(upfront-all|per-feature)`?",
    re.I | re.M,
)


def load_orch_state(project_dir: pathlib.Path) -> dict | None:
    st_path = project_dir / "context" / ".orchestrator-state.json"
    if not st_path.is_file():
        return None
    try:
        return json.loads(st_path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def read_design_cadence(project_dir: pathlib.Path, orch_state: dict | None) -> str:
    ui_ctx = project_dir / "context" / "ui-context.md"
    if ui_ctx.is_file():
        m = DESIGN_CADENCE_RE.search(ui_ctx.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1).lower()
    if orch_state and orch_state.get("design_cadence") in ("upfront-all", "per-feature"):
        return str(orch_state["design_cadence"]).lower()
    return "per-feature"


def check_feature_design_artifacts(
    project_dir: pathlib.Path,
    feat_id: str,
    spec_name: str,
    design_sec: str,
    orch_state: dict | None,
    errors: list[str],
    warnings: list[str],
    *,
    prefix: str = "Design gate",
) -> None:
    design_dir = project_dir / "design"
    design_notes = sorted(design_dir.glob(f"{feat_id}-*.md")) if design_dir.is_dir() else []
    declined = False
    if not design_notes:
        errors.append(
            f"{prefix}: {spec_name} carries '## Design Reference' but design/{feat_id}-*.md is missing"
        )
    else:
        note_txt = design_notes[0].read_text(encoding="utf-8", errors="replace")
        declined = "DECLINED" in note_txt.splitlines()[0] if note_txt.splitlines() else False
        ref_htmls = sorted(design_dir.glob(f"{feat_id}-*-ref.html"))
        if not declined:
            if not ref_htmls:
                errors.append(
                    f"{prefix}: design/{feat_id}-*-ref.html is missing for non-declined design feature {feat_id}"
                )
            else:
                for rh in ref_htmls:
                    if rh.is_symlink() and not rh.exists():
                        errors.append(
                            f"{prefix}: broken symlink {rh.name} for feature {feat_id}"
                        )
                    elif not rh.is_file() or rh.stat().st_size == 0:
                        errors.append(
                            f"{prefix}: empty reference artifact {rh.name} for feature {feat_id}"
                        )
            m_be = re.search(
                r"(?:^|\*\*|\b)design\s+backend(?:\*\*)?\s*:\s*`?([A-Za-z0-9._-]+)`?",
                note_txt,
                re.I | re.M,
            )
            if not m_be:
                warnings.append(
                    f"{prefix}: {design_notes[0].name} omits explicit 'design backend:' declaration"
                )
            elif m_be.group(1).lower() in ("pen", "pen.dev"):
                errors.append(
                    f"{prefix}: {design_notes[0].name} declares retired design backend '{m_be.group(1)}'"
                )
            pngs = sorted(design_dir.glob(f"{feat_id}-*.png"))
            if not pngs and not re.search(r"screenshots?\s+skipped", note_txt, re.I):
                warnings.append(
                    f"{prefix}: no design/{feat_id}-*.png screenshot found (and 'screenshots skipped' not disclosed in {design_notes[0].name})"
                )
    if f"feature {feat_id} designed" not in design_sec.lower():
        errors.append(
            f"{prefix}: progress-tracker.md '## Design' has no 'feature {feat_id} designed' entry"
        )
    if not declined and orch_state:
        f_entry = (orch_state.get("features") or {}).get(feat_id)
        if isinstance(f_entry, dict) and f_entry.get("design_approved") is False:
            errors.append(
                f"{prefix}: feature {feat_id} prototype has not been approved by the engineer yet "
                f"(run `orch-state.py approve-design --feature {feat_id}` after approval)"
            )


def count_review_findings(rev_text: str) -> dict[str, int]:
    """Count real review findings by severity without false hits on headings or negations.

    When a review carries ranked tier headings (`### blocks close`, `### should fix`,
    `### nit`), counts bullet/numbered findings under those headings so lens + ranked
    sections are never double-counted. Otherwise counts inline lens finding lines.
    """
    counts = {"blocks close": 0, "should fix": 0, "nit": 0}
    tier_head_re = re.compile(r"^#{2,3}\s+(blocks[- ]close|should[- ]fix|nits?)\b", re.I)
    placeholder_re = re.compile(
        r"^(?:none\b|no\s+(?:unresolved\s+|open\s+)?(?:finding|blocks[- ]close|should[- ]fix|nit)|(?:zero|0)\s+(?:blocks[- ]close|should[- ]fix|nit))",
        re.I,
    )
    lines = rev_text.splitlines()
    has_tier_headings = any(tier_head_re.match(ln.strip()) for ln in lines)

    if has_tier_headings:
        cur_tier: str | None = None
        for idx, ln in enumerate(lines):
            s = ln.strip()
            mh = tier_head_re.match(s)
            if mh:
                raw = mh.group(1).lower().replace("-", " ")
                cur_tier = "nit" if raw.startswith("nit") else raw
                continue
            if re.match(r"^#{1,3}\s+", s):
                cur_tier = None
                continue
            indent = len(ln) - len(ln.lstrip(" \t"))
            if cur_tier and indent < 2 and re.match(r"^(?:[-*]|\d+\.)\s+", s):
                body = re.sub(r"^(?:[-*]|\d+\.)\s+", "", s).strip()
                if not body or placeholder_re.match(body):
                    continue
                # Inspect top-level item plus any indented sub-bullets for resolved status
                window = s
                for nxt in lines[idx + 1 : idx + 12]:
                    ns = nxt.strip()
                    if not ns:
                        continue
                    nxt_indent = len(nxt) - len(nxt.lstrip(" \t"))
                    if re.match(r"^#{1,3}\s+", ns) or (nxt_indent < 2 and re.match(r"^(?:[-*]|\d+\.)\s+", ns)):
                        break
                    window += " " + ns
                if re.search(r"\b(?:fixed|resolved)\b", window, re.I) and not re.search(
                    r"\b(?:not\s+resolved|status:\s*open|still\s+open)\b", window, re.I
                ):
                    continue
                counts[cur_tier] += 1
        return counts

    inline_re = re.compile(
        r"^\s*(?:(?:[-*]|\d+\.)\s+)?(?:\*\*)?(?:\[[A-Za-z0-9_ -]+\]\s*)?(?:\*\*)?(blocks[- ]close|should[- ]fix|nit)\b",
        re.I,
    )
    neg_re = re.compile(r"\b(?:zero|0|no)\s+(?:blocks[- ]close|should[- ]fix|nits?)\b|\bno\s+findings\b", re.I)
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#") or neg_re.search(s):
            continue
        mi = inline_re.match(s)
        if mi:
            raw = mi.group(1).lower().replace("-", " ")
            key = "nit" if raw.startswith("nit") else raw
            counts[key] += 1
    return counts


def count_ledger_and_reviews(project_dir: pathlib.Path, nn: str | None) -> dict[str, int]:
    counts = {"open_debt": 0, "resolved_debt": 0, "shortcuts": 0, "review_findings": 0}
    debt_path = project_dir / "context" / "debt.md"
    if debt_path.is_file():
        debt_txt = debt_path.read_text(encoding="utf-8", errors="replace")
        counts["open_debt"] = len(re.findall(r"status:\s*open\b", debt_txt, re.I))
        counts["resolved_debt"] = len(re.findall(r"status:\s*(?:resolved|closed)\b", debt_txt, re.I))
        counts["shortcuts"] = len(re.findall(r"\bshortcut:", debt_txt, re.I))

    if nn:
        rev_dir = project_dir / "context" / ".reviews"
        if rev_dir.is_dir():
            for rev_file in sorted(rev_dir.glob(f"{nn}*.md")):
                rev_txt = rev_file.read_text(encoding="utf-8", errors="replace")
                counts["review_findings"] += sum(count_review_findings(rev_txt).values())
    return counts


CHECKBOX_OPEN_RE = re.compile(r"^\s*[-*]\s*\[\s\]", re.MULTILINE)
CHECKBOX_DONE_RE = re.compile(r"^\s*[-*]\s*\[(?:x|X|n/a\b[^\]]*)\]", re.MULTILINE)
REVIEWER_MODEL_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?Reviewer[- ]Model(?:\s*:\s*(?:\*\*)?|\s*(?:\*\*)?\s*:)\s*(?:\*\*)?`?([^\s`*]+)`?",
    re.MULTILINE | re.IGNORECASE,
)


def find_unresolved_blockers(rev_text: str) -> list[str]:
    """Detect unresolved blocks-close findings in a review report.

    Catches both inline lens bullets (`- [Spec] blocks close ...`) and entries under
    `### Blocks close`, ignoring negated statements (`zero/0/no blocks close`) and
    findings explicitly marked fixed/resolved.
    """
    unresolved: list[str] = []
    lines = rev_text.splitlines()
    in_blocks_section = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^#{2,3}\s+blocks[- ]close\b", stripped, re.I):
            in_blocks_section = True
            continue
        if re.match(r"^#{1,3}\s+", stripped):
            in_blocks_section = False
            continue
        if in_blocks_section:
            if not stripped or re.match(r"^(?:none\.?|no\s+(?:unresolved\s+)?blocks[- ]close\b)", stripped, re.I):
                continue
            indent = len(line) - len(line.lstrip(" \t"))
            # Ignore indented sub-bullets (e.g. "- **Resolution (sha):** ...") nested under a parent finding.
            if indent >= 2:
                continue
            if re.match(r"^(?:[-*]|\d+\.)\s+", stripped):
                # Inspect this top-level finding plus indented continuation lines / sub-bullets below it.
                window = stripped
                for nxt in lines[idx + 1 : idx + 12]:
                    ns = nxt.strip()
                    if not ns:
                        continue
                    nxt_indent = len(nxt) - len(nxt.lstrip(" \t"))
                    if re.match(r"^#{1,3}\s+", ns) or (nxt_indent < 2 and re.match(r"^(?:[-*]|\d+\.)\s+", ns)):
                        break
                    window += " " + ns
                if re.search(r"\b(?:fixed|resolved)\b", window, re.I) and not re.search(
                    r"\b(?:not\s+resolved|status:\s*open|still\s+open)\b", window, re.I
                ):
                    continue
                unresolved.append(stripped[:140])
            continue
        if re.search(r"^\s*(?:[-*]|\d+\.)\s*(?:\*\*)?(?:\[[A-Za-z]+\]\s*)?blocks[- ]close\b", line, re.I):
            if re.search(r"\b(?:zero|0|no)\s+blocks[- ]close\b", line, re.I):
                continue
            if re.search(r"\((?:fixed|resolved)\)|\bstatus:\s*(?:fixed|resolved)\b", line, re.I) and not re.search(
                r"\b(?:not\s+resolved|status:\s*open)\b", line, re.I
            ):
                continue
            unresolved.append(stripped[:140])
    return unresolved


MODEL_PLACEHOLDER_TOKEN_RE = re.compile(
    r"(?:^<[^>]+>$|\bhost[- ]assigned\b|\bsubagent\b|\bplaceholder\b|"
    r"^(?:default|auto|tbd|todo|unknown|n/?a|none|same|self|selcy[- ](?:builder|reviewer|designer|scout)|builder|reviewer)$)",
    re.I,
)


def normalize_models_lines(models_body: str) -> str:
    """Normalize multi-line bullets and legacy single-line italic '_build: X — review: Y_' formats."""
    normalized: list[str] = []
    for raw_line in models_body.splitlines():
        ln = raw_line.strip()
        if not ln:
            continue
        # Unwrap outer single-line markdown emphasis (_..._ or *...*) without touching model-internal underscores
        m_u = re.match(r"^_(.+)_$", ln)
        if m_u:
            ln = m_u.group(1).strip()
        else:
            m_a = re.match(r"^\*([^*].+[^*])\*$", ln)
            if m_a:
                ln = m_a.group(1).strip()
        parts = re.split(r"\s+(?:—|--)\s+(?=[A-Za-z][A-Za-z0-9 _-]*\s*:)", ln)
        normalized.extend(parts)
    return "\n".join(normalized)


def extract_role_model_entry(sections: dict[str, str], role: str) -> tuple[str | None, str | None]:
    """Return (raw_value, first_id_token) for '<role>:' inside '## Models'."""
    models_body = normalize_models_lines(sections.get("Models", ""))
    m = re.search(rf"^\s*(?:[-*]\s*)?{re.escape(role)}\s*:\s*(.+?)\s*$", models_body, re.MULTILINE | re.IGNORECASE)
    if not m:
        return None, None
    raw = re.split(r"\s+(?:—|--)\s+", m.group(1).strip())[0].strip()
    if not raw:
        return "", None
    tok = raw.split()[0].strip("`")
    return raw, tok or None


def is_placeholder_model(raw: str | None) -> bool:
    if raw is None or not raw.strip():
        return True
    cleaned = raw.strip().strip("`")
    return bool(MODEL_PLACEHOLDER_TOKEN_RE.search(cleaned))


def extract_build_model(sections: dict[str, str]) -> str | None:
    raw, tok = extract_role_model_entry(sections, "build")
    return None if is_placeholder_model(raw) else tok


def extract_review_model(sections: dict[str, str]) -> str | None:
    raw, tok = extract_role_model_entry(sections, "review")
    return None if is_placeholder_model(raw) else tok


def check_definition_of_done(
    project_dir: pathlib.Path,
    nn: str,
    errors: list[str],
    warnings: list[str],
    *,
    review_scope: str = "feature",
    milestone: str | None = None,
    build_model: str | None = None,
    review_model: str | None = None,
    allow_same_model_review: bool = False,
) -> None:
    """Standing Definition of Done + review blocker/provenance gates.

    Even in blast-radius bundles without `context/testing-standards.md`, any review
    present under `context/.reviews/` is still enforced for unresolved `blocks-close`
    findings, distinct `Reviewer-Model` provenance, and unanswered `- [ ]` checkboxes.
    """
    if review_scope == "defer":
        warnings.append(
            f"DoD review deferred for feature {nn} (--review-scope defer); enforce at milestone finish"
        )
        return

    standards = project_dir / "context" / "testing-standards.md"
    items: list[str] = []
    if standards.is_file():
        std_sections = parse_sections(standards.read_text(encoding="utf-8", errors="replace"))
        items = CHECKBOX_OPEN_RE.findall(std_sections.get("Definition of Done", ""))
        if not items:
            warnings.append(
                "DoD gate skipped: testing-standards.md '## Definition of Done' has no '- [ ]' checklist items (legacy prose form) — "
                "migrate prose criteria to '- [ ] <criterion>' bullets so verify-gate.py enforces the standing DoD bar"
            )

    rev_dir = project_dir / "context" / ".reviews"
    reviews: list[pathlib.Path] = []
    if rev_dir.is_dir():
        if review_scope == "milestone":
            if milestone:
                m_slug = milestone.removeprefix("milestone/")
                m_file = rev_dir / f"milestone-{m_slug}.md"
                if m_file.is_file():
                    reviews = [m_file]
            if not reviews:
                reviews = sorted(rev_dir.glob("milestone-*.md"))
            if not reviews:
                reviews = sorted(rev_dir.glob(f"{nn}*.md"))
        else:
            reviews = sorted(rev_dir.glob(f"{nn}*.md"))

    if not reviews:
        expected = (
            f"context/.reviews/milestone-{milestone.removeprefix('milestone/')}.md (or {nn}*.md)"
            if review_scope == "milestone" and milestone
            else f"context/.reviews/{nn}*.md"
        )
        if items:
            errors.append(
                f"DoD gate: standards carry {len(items)} Definition of Done item(s) but no {expected} exists"
            )
        elif review_scope == "milestone":
            warnings.append(
                f"Review gate: no {expected} found in standards-free / blast-radius bundle"
            )
        return

    block = ""
    reviewer_models: list[str] = []
    open_blockers: list[str] = []
    for rev in reviews:
        rev_text = rev.read_text(encoding="utf-8", errors="replace")
        m_rm = REVIEWER_MODEL_RE.search(rev_text)
        if m_rm:
            reviewer_models.append(m_rm.group(1).strip())
        open_blockers.extend(find_unresolved_blockers(rev_text))
        block += parse_sections(rev_text).get("Definition of Done", "") + "\n"
    if open_blockers:
        errors.append(
            f"Review gate: {len(open_blockers)} unresolved blocks-close finding(s) in review for feature {nn} "
            f"(first: {open_blockers[0]})"
        )
    if build_model:
        if not reviewer_models:
            warnings.append(
                f"Review provenance: no 'Reviewer-Model:' header found in review file(s) for feature {nn}"
            )
        elif all(rm.lower() == build_model.lower() for rm in reviewer_models):
            if allow_same_model_review:
                warnings.append(
                    f"Single-model review allowed via --allow-same-model-review (Reviewer-Model == build model '{build_model}')"
                )
            else:
                errors.append(
                    f"DoD gate: review authored by build model '{build_model}' — fresh-eyes review requires a different model (pass --allow-same-model-review only for explicit single-model tests)"
                )
        elif review_model:
            mismatched = [rm for rm in reviewer_models if rm.lower() != review_model.lower()]
            if mismatched:
                errors.append(
                    f"Review provenance mismatch: Reviewer-Model '{mismatched[0]}' does not match pinned review: model '{review_model}' "
                    "in progress-tracker.md '## Models' — verify the actual reviewer session model and fix the header or update ## Models"
                )
    elif review_model and reviewer_models:
        mismatched = [rm for rm in reviewer_models if rm.lower() != review_model.lower()]
        if mismatched:
            errors.append(
                f"Review provenance mismatch: Reviewer-Model '{mismatched[0]}' does not match pinned review: model '{review_model}' "
                "in progress-tracker.md '## Models' — verify the actual reviewer session model and fix the header or update ## Models"
            )
    if not items:
        unanswered_br = len(CHECKBOX_OPEN_RE.findall(block))
        if unanswered_br:
            errors.append(
                f"DoD gate: {unanswered_br} Definition of Done item(s) left '- [ ]' unanswered for feature {nn}"
            )
        return
    if not block.strip():
        errors.append(
            f"DoD gate: review for feature {nn} has no '## Definition of Done' section"
        )
        return
    unanswered = len(CHECKBOX_OPEN_RE.findall(block))
    answered = len(CHECKBOX_DONE_RE.findall(block))
    if unanswered:
        errors.append(f"DoD gate: {unanswered} Definition of Done item(s) left '- [ ]' unanswered for feature {nn}")
    if answered < len(items):
        errors.append(
            f"DoD gate: review answered {answered} of {len(items)} Definition of Done item(s) for feature {nn}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", help="Path to the SELCy project root")
    parser.add_argument(
        "--mode",
        choices=("bootstrap", "pre-build", "post-build"),
        required=True,
    )
    parser.add_argument("--feature", help="Two-digit feature number, e.g. 04")
    parser.add_argument("--claimed-commit", help="Commit SHA claimed by the builder")
    parser.add_argument(
        "--expected-branch",
        help="Optional git branch name HEAD must match in post-build mode (e.g. feat/04-login or milestone/m1-auth)",
    )
    parser.add_argument(
        "--review-scope",
        choices=("feature", "milestone", "defer"),
        default="feature",
        help="Where DoD review evidence lives: per-feature (default), milestone review file, or deferred to milestone finish",
    )
    parser.add_argument("--milestone", help="Milestone slug when --review-scope milestone is used")
    parser.add_argument(
        "--allow-same-model-review",
        action="store_true",
        help="Explicitly allow Reviewer-Model == build model (for single-model tests; still emits a warning)",
    )
    parser.add_argument(
        "--no-git",
        action="store_true",
        help="Run degraded disk-only verification when engineer acknowledged no git repo",
    )
    args = parser.parse_args()

    project_dir = pathlib.Path(args.project_dir).resolve()
    if args.mode in ("pre-build", "post-build") and not args.feature:
        print("ERROR: --feature <NN> is required for pre-build and post-build modes", file=sys.stderr)
        return 2

    nn: str | None = None
    if args.feature:
        if not re.match(r"^\d{2}[a-z]?$", args.feature):
            print(
                f"ERROR: --feature '{args.feature}' must be zero-padded two digits (e.g. 04 or 11a)",
                file=sys.stderr,
            )
            return 2
        nn = args.feature

    errors: list[str] = []
    warnings: list[str] = []

    rc, inside = run_git(project_dir, "rev-parse", "--is-inside-work-tree")
    has_git = rc == 0 and inside == "true"
    if not has_git and not args.no_git:
        errors.append(
            "Project is not a git repository (pass --no-git only if the engineer explicitly acknowledged degraded no-git mode)"
        )

    sections = check_tracker_and_manifest(project_dir, errors, warnings)
    if not sections:
        return emit(args.mode, nn, has_git, errors, warnings, {})

    if args.mode == "bootstrap":
        goal = sections.get("Current Goal", "").strip()
        if not goal or goal.lower() in ("none", "none.", "- none"):
            errors.append("progress-tracker.md '## Current Goal' is empty")
        if has_git:
            check_seed_commit_baseline(project_dir, args.mode, None, errors)

    if args.mode in ("pre-build", "post-build") and nn:
        if args.mode == "pre-build" and has_git:
            check_seed_commit_baseline(project_dir, args.mode, nn, errors)
        spec_path = find_feature_spec(project_dir, nn)
        if not spec_path:
            errors.append(f"No feature spec matching context/feature-specs/{nn}-*.md")
        else:
            needs_design = spec_requires_design(spec_path)
            if args.mode == "pre-build":
                # Stale marker check (hard FAIL for feature NN; advisory WARN for unresolved global standards markers)
                notes = sections.get("Session Notes", "")
                for line in notes.splitlines():
                    low = line.lower()
                    if "stale:" not in low:
                        continue
                    if nn in line or spec_path.name in line:
                        errors.append(
                            f"Feature {nn} spec is marked stale in Session Notes: {line.strip()}"
                        )
                    elif GLOBAL_CONTEXT_FILE_RE.search(line) and not STALE_CLEARED_RE.search(line):
                        warnings.append(
                            f"Global stale marker in Session Notes (run /selcy-sync and append '[synced YYYY-MM-DD]' when cleared): {line.strip()}"
                        )

                # Branch-slug lint (advisory; catches feat/<NN>-slug drift vs spec filename)
                check_spec_branch_slug(spec_path, nn, warnings)

                # Models check (hard-enforce pinned exact build:/review: model IDs in pre-build)
                raw_build, tok_build = extract_role_model_entry(sections, "build")
                if raw_build is None or is_placeholder_model(raw_build):
                    shown = repr(raw_build) if raw_build is not None else "missing"
                    errors.append(
                        f"Models gate: progress-tracker.md '## Models' requires an exact pinned build: model ID (got {shown}) — "
                        "never leave blank or use prose placeholders like 'host-assigned model'"
                    )
                raw_review, tok_review = extract_role_model_entry(sections, "review")
                if raw_review is None or not raw_review.strip():
                    warnings.append(
                        "progress-tracker.md '## Models' has no pinned review: model yet (required before milestone review)"
                    )
                elif is_placeholder_model(raw_review):
                    errors.append(
                        f"Models gate: progress-tracker.md '## Models' review: must be an exact model ID (got {raw_review!r}) — "
                        "never use prose placeholders"
                    )
                elif tok_build and tok_review and not is_placeholder_model(raw_build) and tok_build.lower() == tok_review.lower():
                    errors.append(
                        f"Models gate: progress-tracker.md '## Models' pins the same model '{tok_build}' for both build: and review: "
                        "— review: must be a different model"
                    )

                # Blast-radius sizing warning (advisory; encourages splitting oversized specs before delegation)
                touches_paths = parse_touches_paths(spec_path)
                non_meta_areas = {
                    p.split("/", 1)[0]
                    for p in touches_paths
                    if "/" in p and p.split("/", 1)[0] not in ("context", "docs", "design")
                }
                if len(touches_paths) > 15 or len(non_meta_areas) >= 4:
                    warnings.append(
                        f"Blast-radius check: {spec_path.name} lists {len(touches_paths)} path(s) across "
                        f"{len(non_meta_areas)} top-level area(s) ({', '.join(sorted(non_meta_areas)) or 'root'}) — "
                        "consider splitting into atomic lettered specs before delegating"
                    )

                # Pre-build Design Reference gate (supports both per-feature and upfront-all cadence)
                orch_state = load_orch_state(project_dir)
                design_cadence = read_design_cadence(project_dir, orch_state)
                design_sec = sections.get("Design", "")
                if design_cadence == "upfront-all":
                    specs_dir = project_dir / "context" / "feature-specs"
                    all_ui_specs = [
                        sp for sp in sorted(specs_dir.glob("*.md"))
                        if re.match(r"^(\d{2}[a-z]?)-", sp.name) and spec_requires_design(sp)
                    ] if specs_dir.is_dir() else []
                    for sp in all_ui_specs:
                        m_id = re.match(r"^(\d{2}[a-z]?)-", sp.name)
                        if not m_id:
                            continue
                        ui_id = m_id.group(1).lower()
                        check_feature_design_artifacts(
                            project_dir,
                            ui_id,
                            sp.name,
                            design_sec,
                            orch_state,
                            errors,
                            warnings,
                            prefix="Design gate (upfront-all)",
                        )
                elif needs_design:
                    check_feature_design_artifacts(
                        project_dir,
                        nn,
                        spec_path.name,
                        design_sec,
                        orch_state,
                        errors,
                        warnings,
                        prefix="Design gate",
                    )

            if args.mode == "post-build":
                completed = sections.get("Completed", "")
                if not re.search(rf"\b{re.escape(nn)}\b", completed):
                    errors.append(
                        f"Tracker gate: feature {nn} is not listed under '## Completed' in progress-tracker.md"
                    )

                in_prog = sections.get("In Progress", "")
                if not has_git and re.search(rf"\b{re.escape(nn)}\b", in_prog) and not TIMESTAMP_RE.search(in_prog):
                    warnings.append(
                        f"No-git mode: '## In Progress' entry for {nn} carried no ISO timestamp"
                    )

                if has_git:
                    rc_st, status_out = run_git(project_dir, "status", "--porcelain")
                    if rc_st == 0 and status_out:
                        dirty_lines = [
                            ln for ln in status_out.splitlines()
                            if ln.strip()
                            and not ln.replace("\\", "/").strip().endswith("context/.orchestrator-state.json")
                        ]
                        if dirty_lines:
                            wiped_dirty: list[str] = []
                            for ln in dirty_lines:
                                m_p = PORCELAIN_LINE_RE.match(ln)
                                if m_p and "D" in m_p.group(1) and is_protected_path(m_p.group(2), project_dir):
                                    wiped_dirty.append(m_p.group(2).strip())
                            if wiped_dirty:
                                errors.append(
                                    "Contract anti-wipe gate: uncommitted deletion of protected SELCy file(s): "
                                    + ", ".join(wiped_dirty)
                                )
                            # Detect contract forgery under context/ specifically
                            forged = [
                                ln for ln in dirty_lines
                                if "context/" in ln.replace("\\", "/")
                                and "context/.reviews/" not in ln.replace("\\", "/")
                                and "context/.orchestrator-state.json" not in ln.replace("\\", "/")
                            ]
                            if forged:
                                errors.append(
                                    "Contract drift / forgery suspected: uncommitted changes in context/ contracts: "
                                    + "; ".join(forged)
                                )
                            errors.append(
                                f"Working tree is not clean ({len(dirty_lines)} dirty file(s)) — possible hallucinated commit"
                            )

                    check_committed_contract_deletions(project_dir, nn, args.claimed_commit, errors)
                    _st_for_ms = load_orch_state(project_dir)
                    eff_milestone = args.milestone or (_st_for_ms.get("milestone") if _st_for_ms else None)
                    check_committed_context_modifications(
                        project_dir, spec_path, nn, args.claimed_commit, warnings, milestone=eff_milestone
                    )

                    if args.expected_branch:
                        rc_br, cur_branch = run_git(project_dir, "rev-parse", "--abbrev-ref", "HEAD")
                        if rc_br == 0 and cur_branch != args.expected_branch:
                            errors.append(
                                f"Branch gate: expected HEAD on '{args.expected_branch}', found '{cur_branch}'"
                            )

                    if args.claimed_commit:
                        rc_c, obj_type = run_git(project_dir, "cat-file", "-t", args.claimed_commit)
                        if rc_c != 0 or obj_type != "commit":
                            errors.append(
                                f"Hallucinated commit: claimed SHA '{args.claimed_commit}' does not exist in git"
                            )

                    rc_t1, _ = run_git(project_dir, "rev-parse", "--verify", f"refs/tags/feat-{nn}")
                    rc_t2, _ = run_git(project_dir, "rev-parse", "--verify", f"refs/tags/cp{nn}")
                    if rc_t1 != 0 and rc_t2 != 0:
                        warnings.append(
                            f"No git tag 'feat-{nn}' (or 'cp{nn}') found for completed feature {nn}"
                        )

                if needs_design:
                    design_dir = project_dir / "design"
                    ref_htmls = sorted(design_dir.glob(f"{nn}-*-ref.html")) if design_dir.is_dir() else []
                    check_doc = project_dir / "docs" / "CHECK.md"
                    if ref_htmls and (not check_doc.is_file() or check_doc.stat().st_size == 0):
                        errors.append(
                            f"Design compliance gate: design/{nn}-*-ref.html exists but docs/CHECK.md compliance note is missing"
                        )

                check_definition_of_done(
                    project_dir,
                    nn,
                    errors,
                    warnings,
                    review_scope=args.review_scope,
                    milestone=args.milestone,
                    build_model=extract_build_model(sections),
                    review_model=extract_review_model(sections),
                    allow_same_model_review=args.allow_same_model_review,
                )

    counts = count_ledger_and_reviews(project_dir, nn)
    return emit(args.mode, nn, has_git, errors, warnings, counts)


def emit(
    mode: str,
    feature: str | None,
    has_git: bool,
    errors: list[str],
    warnings: list[str],
    counts: dict[str, int],
) -> int:
    passed = len(errors) == 0
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    for e in errors:
        print(f"FAIL: {e}", file=sys.stderr)

    payload = {
        "ok": passed,
        "mode": mode,
        "feature": feature,
        "degradedNoGit": not has_git,
        "errors": errors,
        "warnings": warnings,
        "artifactCounts": counts,
    }
    print(json.dumps(payload, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
