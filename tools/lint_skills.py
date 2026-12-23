#!/usr/bin/env python3
"""Comprehensive structural, link, budget, portability, and anti-drift linter for SELCy skills.

Enforces rules beyond frontmatter schema validation (validate_skills.py) and
/selcy-* cross-references (check_refs.py):
  1. Host-safe YAML frontmatter (no tab indentation, unclosed quotes, unquoted ': ',
     or non-spec top-level keys that break strict YAML clients).
  2. Description quality: <= 1024 chars and includes an explicit positive trigger
     ("Use when ...", "Use before ...", "Use after ...", "Use during ...").
  3. Context budget & layout: every SKILL.md <= 500 lines, no empty subdirectories,
     kebab-case supporting .md filenames.
  4. Reference & script link integrity: every `references/...` and `scripts/...`
     link (outside fenced code blocks) resolves inside the owning skill directory,
     and `#anchor` fragments match real ATX heading slugs.
  5. Anti-drift & portability across the repo:
     - Skill-count claims ("fourteen skills") match actual skill directories on disk.
     - No retired `.pen` artifact paths, `Backend A`, or "three backends" claims.
     - No machine-specific `/root/`, pinned `chromium-<rev>`, or personal user paths.
     - Single-language English enforcement across all repo markdown files.

Exits 0 when all checks pass, 1 on any violation.

Usage:
    python tools/lint_skills.py
"""

from __future__ import annotations

import os
import pathlib
import re
import sys
import unicodedata

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"
SELF_PATH = pathlib.Path(__file__).resolve()

MAX_DESCRIPTION_LEN = 1024
MAX_SKILL_LINES = 500

SPEC_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TRIGGER_POS_RE = re.compile(r"\buse (?:this |it )?(?:when|before|after|during)\b", re.I)
TRIGGER_NEG_RE = re.compile(
    r"\b(?:do not|don't|never) use (?:this |it )?(?:when|before|after|during)\b", re.I
)

# Matches references/... or scripts/... links in prose, plus explicit relative markdown links [label](target.md#anchor).
RESOURCE_LINK_RE = re.compile(
    r"(?<![A-Za-z0-9._/<$-])((?:\.\./)*(?:references|scripts)/[A-Za-z0-9._/*-]+)(?:#([A-Za-z0-9_-]+))?"
)
MD_RELATIVE_LINK_RE = re.compile(
    r"\[[^\]]+\]\((?!https?://|mailto:|#|file://)([A-Za-z0-9._/-]+\.md)(?:#([A-Za-z0-9_-]+))?\)"
)

RETIRED_BACKEND_RE = re.compile(
    r"(?<![A-Za-z0-9])\.pen\b|\bBackend A\b|\bthree (?:design )?backends\b", re.I
)

MACHINE_PATH_RE = re.compile(
    r"/root/|chromium-\d+|C:\\Users\\ADIB", re.I
)

INDONESIAN_PROSE_RE = re.compile(
    r"\b(tidak|bukan|jangan|harus|kalau|dengan|untuk|sebelum|sesudah|setelah|"
    r"adalah|karena|supaya|seperti|atau|hanya|sudah|belum|menunggu|persetujuan|"
    r"keputusan|pembayaran|utang|antrian|konsekuensi|pencegahan|jebakan|artifak|"
    r"diramaikan|dibangun|dipakai)\b",
    re.I,
)

NUMBER_WORDS = {
    10: "ten",
    11: "eleven",
    12: "twelve",
    13: "thirteen",
    14: "fourteen",
    15: "fifteen",
    16: "sixteen",
}


def strip_fenced_code_blocks(text: str) -> str:
    """Replace lines inside CommonMark backtick/tilde code fences with empty lines."""
    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0

    for line in text.splitlines():
        if fence_char is not None:
            m_close = re.match(r"^[ \t]*(`{3,}|~{3,})[ \t]*$", line)
            if (
                m_close
                and m_close.group(1)[0] == fence_char
                and len(m_close.group(1)) >= fence_len
            ):
                fence_char = None
                fence_len = 0
            out.append("")
            continue

        m_open = re.match(r"^[ \t]*(`{3,}|~{3,})(.*)$", line)
        if m_open and not (m_open.group(1)[0] == "`" and "`" in m_open.group(2)):
            fence_char = m_open.group(1)[0]
            fence_len = len(m_open.group(1))
            out.append("")
            continue

        out.append(line)
    return "\n".join(out)


def slugify_heading(heading: str) -> str:
    """GitHub-compatible ATX heading anchor slug."""
    def _repl(m: re.Match[str]) -> str:
        if m.group(1):
            return m.group(2)
        if m.group(3) is not None:
            return m.group(3)
        return ""

    cleaned = re.sub(r"(`+)([\s\S]*?)\1|!?\[([^\]]*)\]\([^)]*\)|<[^>]+>", _repl, heading)
    out_chars: list[str] = []
    for ch in cleaned.lower():
        cat = unicodedata.category(ch)
        if cat[0] in ("L", "M", "N") or ch in ("_", "-", " "):
            out_chars.append(ch)
    return "".join(out_chars).replace(" ", "-")


def heading_anchors(md_file: pathlib.Path) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    prose = strip_fenced_code_blocks(md_file.read_text(encoding="utf-8", errors="replace"))
    for line in prose.splitlines():
        m = re.match(r"^ {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$", line)
        if not m:
            continue
        slug = slugify_heading(m.group(1))
        count = seen.get(slug, 0)
        anchor = slug if count == 0 else f"{slug}-{count}"
        while anchor in anchors:
            count += 1
            anchor = f"{slug}-{count}"
        anchors.add(anchor)
        seen[slug] = count + 1
    return anchors


def closing_quote_index(val: str) -> int:
    quote = val[0]
    i = 1
    while i < len(val):
        if quote == '"' and val[i] == "\\":
            i += 2
            continue
        if val[i] == quote:
            if quote == "'" and i + 1 < len(val) and val[i + 1] == "'":
                i += 2
                continue
            return i
        i += 1
    return -1


def check_frontmatter(skill_dir: pathlib.Path, text: str) -> list[str]:
    errors: list[str] = []
    m = re.match(r"^---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*\r?\n", text)
    if not m:
        return ["Missing or malformed YAML frontmatter block at top of SKILL.md"]

    fm_lines = m.group(1).splitlines()
    parsed: dict[str, str] = {}

    for idx, line in enumerate(fm_lines, start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^ *\t", line):
            errors.append(f"L{idx}: YAML frontmatter indents with a tab")
            continue

        top_m = re.match(r"^([A-Za-z0-9_-]+)\s*:(.*)$", line)
        if not top_m:
            continue

        key, raw_val = top_m.group(1), top_m.group(2).strip()
        if key not in SPEC_FRONTMATTER_KEYS:
            errors.append(
                f"L{idx}: frontmatter key '{key}' is not allowed by Agent Skills spec "
                f"({', '.join(sorted(SPEC_FRONTMATTER_KEYS))})"
            )

        if not raw_val:
            parsed[key] = ""
            continue

        if raw_val[0] in ('"', "'"):
            close = closing_quote_index(raw_val)
            if close == -1:
                errors.append(f"L{idx}: unclosed {raw_val[0]} quote in frontmatter")
            elif close != len(raw_val) - 1:
                errors.append(f"L{idx}: quote closes before end of value in frontmatter")
            parsed[key] = raw_val[1:-1] if close == len(raw_val) - 1 else raw_val
        else:
            if re.match(r"^[`@%*,]", raw_val):
                errors.append(
                    f"L{idx}: unquoted YAML scalar starts with reserved indicator '{raw_val[0]}'"
                )
            elif re.match(r"^[|>]\S", raw_val):
                errors.append(f"L{idx}: invalid single-line block scalar header '{raw_val[0]}'")
            elif re.search(r":(?:\s|$)", raw_val):
                errors.append(f"L{idx}: unquoted YAML value contains ': ' — wrap in quotes")
            parsed[key] = raw_val

    dir_name = skill_dir.name
    if not KEBAB_CASE_RE.match(dir_name):
        errors.append(f"Directory name '{dir_name}' is not lowercase-hyphen-separated")

    if parsed.get("name") != dir_name:
        errors.append(
            f"Frontmatter name '{parsed.get('name')}' does not match directory '{dir_name}'"
        )

    desc = parsed.get("description", "")
    if not desc:
        errors.append("Missing required frontmatter 'description'")
    else:
        if len(desc) > MAX_DESCRIPTION_LEN:
            errors.append(
                f"Description length ({len(desc)}) exceeds {MAX_DESCRIPTION_LEN} characters"
            )
        stripped_neg = TRIGGER_NEG_RE.sub("", desc)
        if not TRIGGER_POS_RE.search(stripped_neg):
            errors.append(
                "Description has no positive trigger clause ('Use when ...', 'Use before ...', 'Use after ...')"
            )

    return errors


def is_effectively_empty(directory: pathlib.Path) -> bool:
    for root, _, files in os.walk(directory):
        if files:
            return False
    return True


def check_layout_and_links(skill_dir: pathlib.Path, text: str) -> list[str]:
    errors: list[str] = []

    line_count = len(text.splitlines())
    if line_count > MAX_SKILL_LINES:
        errors.append(
            f"SKILL.md is {line_count} lines — exceeds {MAX_SKILL_LINES}-line context budget"
        )

    # Check subdirectories & supporting .md naming
    for item in sorted(skill_dir.rglob("*")):
        rel = item.relative_to(skill_dir).as_posix()
        if item.is_dir():
            if is_effectively_empty(item):
                errors.append(f"Empty directory '{rel}/' inside skill")
            continue
        if item.suffix == ".md" and item.name not in ("SKILL.md", "README.md"):
            stem = item.stem
            if not KEBAB_CASE_RE.match(stem):
                errors.append(f"Supporting file '{rel}' is not lowercase-hyphen-separated")

    # Check references/ and scripts/ links in SKILL.md and references/*.md
    md_to_scan = [skill_dir / "SKILL.md"]
    refs_dir = skill_dir / "references"
    if refs_dir.is_dir():
        md_to_scan.extend(sorted(refs_dir.glob("*.md")))

    for md_file in md_to_scan:
        prose = strip_fenced_code_blocks(
            md_file.read_text(encoding="utf-8", errors="replace")
        )
        rel_md = md_file.relative_to(REPO_ROOT).as_posix()
        for lineno, line in enumerate(prose.splitlines(), start=1):
            candidates = [
                (m.group(1).rstrip(".,;:"), m.group(2))
                for m in RESOURCE_LINK_RE.finditer(line)
            ] + [
                (m.group(1), m.group(2))
                for m in MD_RELATIVE_LINK_RE.finditer(line)
            ]
            seen_on_line: set[tuple[str, str | None]] = set()
            for raw_link, anchor in candidates:
                if (raw_link, anchor) in seen_on_line:
                    continue
                seen_on_line.add((raw_link, anchor))
                # Wildcard patterns like references/magicui-components/*.json verify parent dir + glob match
                if "*" in raw_link:
                    matches = list(md_file.parent.glob(raw_link))
                    if not matches:
                        errors.append(
                            f"{rel_md}:{lineno}: wildcard reference '{raw_link}' matches no files"
                        )
                    continue

                target = (md_file.parent / raw_link).resolve()
                try:
                    target.relative_to(skill_dir.resolve())
                except ValueError:
                    errors.append(
                        f"{rel_md}:{lineno}: link '{raw_link}' escapes skill directory (breaks per-skill installs)"
                    )
                    continue

                if not target.exists():
                    errors.append(
                        f"{rel_md}:{lineno}: link '{raw_link}' points to non-existent target"
                    )
                    continue

                if anchor and target.is_file() and target.suffix == ".md":
                    if anchor not in heading_anchors(target):
                        errors.append(
                            f"{rel_md}:{lineno}: anchor '#{anchor}' not found in '{raw_link}'"
                        )

    return errors


def check_repo_wide_drift(skill_dirs: list[pathlib.Path]) -> list[str]:
    errors: list[str] = []
    skill_count = len(skill_dirs)
    expected_word = NUMBER_WORDS.get(skill_count, str(skill_count))
    routable_word = NUMBER_WORDS.get(skill_count - 2, str(skill_count - 2))

    # 1. Skill count parity in README.md and selcy-orchestrator/SKILL.md
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8", errors="replace")
    if f"all {expected_word}" not in readme.lower() or f"the {expected_word} skills" not in readme.lower():
        errors.append(
            f"README.md skill-count prose drifted from actual count ({skill_count} / '{expected_word}')"
        )

    orch_md = (
        SKILLS_ROOT / "orchestrator" / "selcy-orchestrator" / "SKILL.md"
    ).read_text(encoding="utf-8", errors="replace")
    if f"{expected_word} skills" not in orch_md.lower() or f"{routable_word} routable skills" not in orch_md.lower():
        errors.append(
            f"selcy-orchestrator/SKILL.md skill-count prose drifted (expected '{expected_word} skills' & '{routable_word} routable skills')"
        )

    # 2. Scan all repo files for hardcoded machine paths, retired backends, and mixed-language prose
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or ".git" in path.parts or path.resolve() == SELF_PATH:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()

        if path.suffix in (".md", ".py", ".sh", ".ps1", ".mjs"):
            raw = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(raw.splitlines(), start=1):
                m_path = MACHINE_PATH_RE.search(line)
                if m_path:
                    errors.append(
                        f"{rel}:{lineno}: machine-specific path or pinned browser revision '{m_path.group(0)}'"
                    )

        if path.suffix == ".md":
            raw = path.read_text(encoding="utf-8", errors="replace")
            prose = strip_fenced_code_blocks(raw)
            for lineno, line in enumerate(prose.splitlines(), start=1):
                m_ret = RETIRED_BACKEND_RE.search(line)
                if m_ret and "retired" not in line.lower():
                    errors.append(
                        f"{rel}:{lineno}: stale backend reference '{m_ret.group(0)}' without 'retired' marker"
                    )
                m_id = INDONESIAN_PROSE_RE.search(line)
                if m_id:
                    errors.append(
                        f"{rel}:{lineno}: mixed-language Indonesian word '{m_id.group(0)}' in public English doc"
                    )

    # 3. Model-neutral role templates under agents/*.md (optional directory)
    agents_dir = REPO_ROOT / "agents"
    if agents_dir.is_dir():
        known_skills = {d.name for d in skill_dirs}
        optional_skills = {"impeccable"}
        required_agent_keys = {
            "name",
            "description",
            "role",
            "default_effort",
            "write_access",
            "env_policy",
            "skills",
        }
        for md in sorted(agents_dir.glob("*.md")):
            if md.name == "README.md":
                continue
            rel = md.relative_to(REPO_ROOT).as_posix()
            raw = md.read_text(encoding="utf-8", errors="replace")
            m_fm = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", raw)
            if not m_fm:
                errors.append(f"{rel}: missing YAML frontmatter")
                continue
            fm_lines = m_fm.group(1).splitlines()
            present_keys: set[str] = set()
            in_skills = False
            for line in fm_lines:
                if re.match(r"^\s*model\s*:", line):
                    errors.append(f"{rel}: model-neutral template must not hardcode 'model:'")
                if re.search(r"\bomniroute/", line, re.I):
                    errors.append(f"{rel}: must not hardcode provider 'omniroute/'")
                m_kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
                if m_kv:
                    key = m_kv.group(1)
                    present_keys.add(key)
                    in_skills = key == "skills"
                    continue
                if in_skills:
                    m_item = re.match(r"^\s+-\s+(.+)$", line)
                    if m_item:
                        sk = m_item.group(1).strip().strip('"').strip("'")
                        if "*" not in sk and sk not in known_skills and sk not in optional_skills:
                            errors.append(f"{rel}: unknown skill '{sk}' in skills list")
            missing = sorted(required_agent_keys - present_keys)
            if missing:
                errors.append(f"{rel}: missing required frontmatter keys: {', '.join(missing)}")

    return errors


def main() -> int:
    skill_dirs = sorted(
        d for d in SKILLS_ROOT.glob("*/*/") if (d / "SKILL.md").is_file()
    )
    if not skill_dirs:
        print(f"ERROR: no SKILL.md found under {SKILLS_ROOT}", file=sys.stderr)
        return 2

    total_errors = 0
    print(f"Linting {len(skill_dirs)} skills under {SKILLS_ROOT} (budget <= {MAX_SKILL_LINES} lines)")
    for skill_dir in skill_dirs:
        rel = skill_dir.relative_to(SKILLS_ROOT).as_posix()
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        line_count = len(text.splitlines())
        errs = check_frontmatter(skill_dir, text) + check_layout_and_links(skill_dir, text)
        if errs:
            total_errors += len(errs)
            print(f"FAIL  {rel} ({line_count} lines)")
            for e in errs:
                print(f"      - {e}")
        else:
            print(f"PASS  {rel:40s} ({line_count:3d} lines)")

    drift_errs = check_repo_wide_drift(skill_dirs)
    if drift_errs:
        total_errors += len(drift_errs)
        print("\n== Repo-wide anti-drift & portability violations ==")
        for e in drift_errs:
            print(f"  FAIL  {e}")

    print()
    if total_errors:
        print(f"FAILED: {total_errors} lint violation(s)")
        return 1

    print(f"All {len(skill_dirs)} skills + repo anti-drift checks PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
