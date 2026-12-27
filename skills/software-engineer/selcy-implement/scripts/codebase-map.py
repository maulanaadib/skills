#!/usr/bin/env python3
"""Zero-token codebase symbol map for selcy-implement and selcy-debug.

Scans tracked source files (`git ls-files`, falling back to a bounded directory
walk when outside git) and prints one line per directory listing exported or
top-level functions, classes, components, and types inside a compact character
budget (default 2400 chars).

Purpose: give a fresh per-feature builder instant visibility into existing
shared helpers, services, domain types, and UI components (<0.5s, zero LLM
tokens) so it reuses existing project modules instead of burning 15-30 blind
search turns or duplicating helpers across features.

Usage:
    python3 scripts/codebase-map.py [project-dir] [--max-chars 2400] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

DEFAULT_MAX_CHARS = 2400
MAX_FILES = 4000
MAX_READ_BYTES = 65536

SRC_EXT_TO_LANG = {
    ".py": "py",
    ".js": "js",
    ".jsx": "js",
    ".mjs": "js",
    ".cjs": "js",
    ".ts": "js",
    ".tsx": "js",
    ".go": "go",
    ".rs": "rs",
    ".rb": "rb",
    ".java": "jvm",
    ".kt": "jvm",
    ".cs": "jvm",
    ".php": "jvm",
    ".swift": "jvm",
}

SKIP_DIR_NAMES = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "out",
    ".next",
    ".nuxt",
    ".turbo",
    "vendor",
    "venv",
    ".venv",
    "__pycache__",
    "coverage",
    "target",
    "migrations",
    "versions",
    "fixtures",
    "test",
    "tests",
    "__tests__",
    "e2e",
    "spec",
    "specs",
    "context",
    "design",
    "docs",
}

SKIP_FILE_RE = re.compile(
    r"(?:^|/)(?:test_[^/]+|[^/]+(?:\.test|\.spec|_test|\.gen|\.min|\.d)\.[a-z0-9]+)$",
    re.I,
)

SHARED_PRIORITY_RE = re.compile(
    r"(?:^|/)(?:core|shared|common|lib|utils?|helpers?|services?|components?|hooks?|domain|application)(?:/|$)",
    re.I,
)

CORE_FIRST_RE = re.compile(r"(?:^|/)(?:core|shared|common|lib|utils?|helpers?)(?:/|$)", re.I)

PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "py": [
        re.compile(r"^(?:async\s+)?def\s+([A-Za-z]\w*)", re.M),
        re.compile(r"^class\s+([A-Za-z]\w*)", re.M),
    ],
    "js": [
        re.compile(
            r"^export\s+(?:default\s+)?(?:async\s+)?(?:function\*?|class|const|let|var|interface|type|enum)\s+([A-Za-z_$][\w$]*)",
            re.M,
        ),
        re.compile(r"^export\s*\{([^}]+)\}", re.M),
    ],
    "go": [
        re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)", re.M),
        re.compile(r"^type\s+([A-Z]\w*)", re.M),
    ],
    "rs": [
        re.compile(r"^pub\s+(?:async\s+)?(?:fn|struct|enum|trait|type)\s+(\w+)", re.M),
    ],
    "rb": [
        re.compile(r"^\s*(?:def|class|module)\s+([A-Za-z][\w.]*)", re.M),
    ],
    "jvm": [
        re.compile(
            r"^\s*(?:public\s+)?(?:static\s+)?(?:final\s+)?(?:class|interface|enum|record)\s+(\w+)",
            re.M,
        ),
    ],
}

EXPORT_SPEC_RE = re.compile(r"^(?:type\s+)?(?:[\w$]+\s+as\s+)?([A-Za-z_$][\w$]*)$")


def is_skipped_relpath(rel_posix: str) -> bool:
    parts = rel_posix.split("/")
    for seg in parts[:-1]:
        if seg in SKIP_DIR_NAMES or seg.startswith("."):
            return True
    if SKIP_FILE_RE.search(rel_posix):
        return True
    return False


def list_source_files(root: pathlib.Path) -> list[str]:
    candidates: list[str] = []
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            candidates = [ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip()]
    except OSError:
        pass

    if not candidates:
        def _walk(cur: pathlib.Path, depth: int) -> None:
            if depth > 7 or len(candidates) >= MAX_FILES * 4:
                return
            try:
                entries = sorted(cur.iterdir(), key=lambda p: p.name)
            except OSError:
                return
            for ent in entries:
                if ent.name.startswith("."):
                    continue
                rel = ent.relative_to(root).as_posix()
                if ent.is_dir():
                    if ent.name not in SKIP_DIR_NAMES:
                        _walk(ent, depth + 1)
                elif ent.is_file():
                    candidates.append(rel)

        _walk(root, 0)

    filtered: list[str] = []
    for rel in candidates:
        ext = pathlib.Path(rel).suffix.lower()
        if ext not in SRC_EXT_TO_LANG:
            continue
        if is_skipped_relpath(rel):
            continue
        filtered.append(rel)
        if len(filtered) >= MAX_FILES:
            break
    return filtered


def extract_symbols(rel_path: str, text: str) -> list[str]:
    ext = pathlib.Path(rel_path).suffix.lower()
    lang = SRC_EXT_TO_LANG.get(ext)
    if not lang:
        return []
    hits: list[tuple[int, str]] = []
    for pat in PATTERNS.get(lang, []):
        for m in pat.finditer(text):
            chunk = m.group(1)
            for piece in chunk.split(","):
                sm = EXPORT_SPEC_RE.match(piece.strip())
                if not sm:
                    continue
                sym = sm.group(1)
                if not sym.startswith("_"):
                    hits.append((m.start(), sym))
    hits.sort(key=lambda x: x[0])
    found: list[str] = []
    for _, sym in hits:
        if sym not in found:
            found.append(sym)
    return found


def dir_priority_key(dir_posix: str) -> tuple[int, int, str]:
    if CORE_FIRST_RE.search(dir_posix):
        return (0, 0, dir_posix)
    if SHARED_PRIORITY_RE.search(dir_posix):
        return (0, 1, dir_posix)
    return (1, 0, dir_posix)


def build_codebase_map(root: pathlib.Path, max_chars: int = DEFAULT_MAX_CHARS) -> dict:
    files = list_source_files(root)
    by_dir: dict[str, list[list[str]]] = {}
    for rel in sorted(files):
        full = root / rel
        try:
            if full.is_symlink() or not full.is_file():
                continue
            raw = full.read_bytes()[:MAX_READ_BYTES].decode("utf-8", errors="replace")
        except OSError:
            continue
        syms = extract_symbols(rel, raw)
        if not syms:
            continue
        parent = pathlib.Path(rel).parent.as_posix()
        by_dir.setdefault(parent, []).append(syms)

    ordered_dirs = sorted(by_dir.keys(), key=dir_priority_key)
    entries: list[dict] = []
    lines: list[str] = []
    used = 0
    omitted = 0

    for d in ordered_dirs:
        per_file = by_dir[d]
        cap_per_file = 2 if len(per_file) > 8 else 5
        merged: list[str] = []
        for s_list in per_file:
            for sym in s_list[:cap_per_file]:
                if sym not in merged:
                    merged.append(sym)
        shown = merged[:25]
        suffix = ", ..." if len(merged) > 25 else ""
        label = "." if d == "." else f"{d}/"
        line = f"{label}: {', '.join(shown)}{suffix}"
        if used + len(line) + 1 > max_chars and lines:
            omitted += 1
            continue
        lines.append(line)
        used += len(line) + 1
        entries.append({"directory": label, "symbols": shown, "truncated": len(merged) > 25})

    text = ""
    if lines:
        header = "Codebase map (existing exports — reuse before creating new helpers; read a file only when needed):"
        footer = f"\n({omitted} additional folder(s) omitted by --max-chars budget)" if omitted else ""
        text = header + "\n" + "\n".join(lines) + footer

    return {
        "ok": True,
        "project_dir": str(root),
        "scanned_files": len(files),
        "directories": entries,
        "omitted_directories": omitted,
        "text": text,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", nargs="?", default=".")
    parser.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()

    root = pathlib.Path(args.project_dir).resolve()
    if not root.is_dir():
        print(f"ERROR: project directory not found: {root}", file=sys.stderr)
        return 2

    result = build_codebase_map(root, max_chars=max(200, args.max_chars))
    if args.json:
        print(json.dumps(result, indent=2))
    elif result["text"]:
        print(result["text"])
    else:
        print("Codebase map: (no source exports found yet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
