#!/usr/bin/env python3
"""Deterministic anti-slop, token, and contract checker for SELCy design artifacts.

Mechanically verifies the visual contract produced by /selcy-design before handoff:
  1. Design note (`design/<NN>-*.md`):
     - Recognizes explicit `DECLINED` notes and enforces honest empty gate fields.
     - For non-declined notes, verifies `design backend:` (`open-design`,
       `open-design-windows`, or `static-html-fallback`; rejects retired `pen`/`pen.dev`),
       verifies all seven required sections/fields, checks non-empty reference
       declaration, checks linked `-ref.html` existence, and checks `.png` screenshot
       presence (or explicit `"screenshots skipped"` disclosure).
  2. Artifact HTML (`design/<NN>-*-ref.html`):
     - Demo JS dialogs (`alert(`, `prompt(`, `confirm(`) -> FAIL
     - Emoji used as UI icons in visible HTML markup -> FAIL
     - Unratified AI default indigo/violet/purple hexes or utility classes not listed
       in `context/ui-context.md` -> FAIL
     - Placeholder copy (`Lorem ipsum`, `John Doe`, `Jane Doe`, `Acme Corp`) -> FAIL
     - Generic bare CTA microcopy (`Click here`, `Submit`, `Learn more`, `Read more`) -> FAIL
     - External framework CDN scripts in `static-html-fallback` mode -> FAIL
     - Hex token alignment against `context/ui-context.md` (warning or `--strict-tokens` error)
     - Responsive `@media` coverage when mobile `390px` breakpoint is declared

Zero external dependencies (Python 3 stdlib only). Emits JSON to stdout.
Exits 0 when clean, 1 on gate failures, 2 on invalid CLI arguments.

Usage:
    python3 scripts/check-design-artifact.py <project-dir> --feature 01
    python3 scripts/check-design-artifact.py <project-dir> --feature 02a --strict-tokens
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import pathlib
import re
import sys

VALID_BACKENDS = ("open-design", "open-design-windows", "static-html-fallback")
RETIRED_BACKENDS = ("pen", "pen.dev")

DEMO_JS_RE = re.compile(r"\b(?:alert|prompt|confirm)\s*\(", re.I)

# Pictographic / UI-icon emoji ranges; deliberately excludes clean typographic glyphs
# (arrows, multiply/close ×, check ✓, currency symbols, dashes, bullets).
EMOJI_ICON_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"  # misc symbols & pictographs
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F680-\U0001F6FF"  # transport & map
    "\U0001F7E0-\U0001F7FF"  # colored circles/squares
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "\U0001FA70-\U0001FAFF"  # extended pictographs
    "\u2699\u26A0\u26A1\u26C4\u26D4\u26F5\u26FA\u26FD"
    "\u2705\u2728\u274C\u274E\u2753-\u2757\u2764"
    "]"
)

AI_DEFAULT_PURPLE_HEXES = ("#6366f1", "#8b5cf6", "#7c3aed", "#4f46e5", "#a855f7", "#9333ea")
AI_DEFAULT_PURPLE_CLASS_RE = re.compile(
    r"\b(?:bg|text|border|from|to|via|ring|fill|stroke)-(?:indigo|violet|purple)-\d{2,3}\b",
    re.I,
)

PLACEHOLDER_COPY_RE = re.compile(
    r"\b(?:lorem\s+ipsum|dolor\s+sit\s+amet|john\s+doe|jane\s+doe|acme\s+corp)\b",
    re.I,
)

GENERIC_CTA_VALUES = {"click here", "submit", "learn more", "read more"}
CTA_ELEMENT_RE = re.compile(
    r"<(button|a)\b[^>]*>([\s\S]*?)</\1>",
    re.I,
)
INPUT_SUBMIT_RE = re.compile(
    r"<input\b[^>]*type\s*=\s*[\"']?submit[\"']?[^>]*value\s*=\s*[\"']([^\"']+)[\"'][^>]*>",
    re.I,
)
EXTERNAL_CDN_RE = re.compile(
    r"(?:src|href)\s*=\s*[\"']https?://(?:cdn\.tailwindcss\.com|unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com|stackpath\.bootstrapcdn\.com)[^\"']*[\"']",
    re.I,
)
HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
BACKEND_LINE_RE = re.compile(
    r"(?:^|\*\*|\b)design\s+backend(?:\*\*)?\s*:\s*`?([A-Za-z0-9._-]+)`?",
    re.I | re.M,
)

REQUIRED_NOTE_FIELDS: list[tuple[str, re.Pattern[str]]] = [
    ("Frame index", re.compile(r"(?:^#+\s*|\*\*)(?:frame\s+index|screens?)\b", re.I | re.M)),
    ("Tokens used", re.compile(r"(?:^#+\s*|\*\*)tokens?(?:\s+used)?\b", re.I | re.M)),
    (
        "Intentional cross-breakpoint differences",
        re.compile(r"(?:^#+\s*|\*\*)(?:intentional\s+)?(?:cross-breakpoint|breakpoints?)\b", re.I | re.M),
    ),
    ("Ready-made components", re.compile(r"(?:^#+\s*|\*\*)(?:ready-made\s+)?components?\b", re.I | re.M)),
    ("References used", re.compile(r"(?:^#+\s*|\*\*)references?(?:\s+used)?\b", re.I | re.M)),
    ("Undrawn states", re.compile(r"(?:^#+\s*|\*\*)undrawn\s+states?\b", re.I | re.M)),
    ("Artifact locations", re.compile(r"(?:^#+\s*|\*\*)artifact(?:\s+locations?|path|s)?\b", re.I | re.M)),
]


def strip_non_visible_html(raw_html: str) -> str:
    """Remove HTML comments, <script>, and <style> blocks for visible-markup scans."""
    out = re.sub(r"<!--[\s\S]*?-->", " ", raw_html)
    out = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", " ", out, flags=re.I)
    out = re.sub(r"<style\b[^>]*>[\s\S]*?</style>", " ", out, flags=re.I)
    return out


def extract_js_surfaces(raw_html: str) -> str:
    """Return contents of <script> blocks and inline on* event handler attributes."""
    parts: list[str] = []
    for m in re.finditer(r"<script\b[^>]*>([\s\S]*?)</script>", raw_html, flags=re.I):
        parts.append(m.group(1))
    for m in re.finditer(r"\bon[a-z]+\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", raw_html, flags=re.I):
        parts.append(m.group(1) or m.group(2) or "")
    return "\n".join(parts)


def extract_ui_context_tokens(ui_ctx_path: pathlib.Path | None) -> tuple[set[str], str]:
    if not ui_ctx_path or not ui_ctx_path.is_file():
        return set(), ""
    text = ui_ctx_path.read_text(encoding="utf-8", errors="replace")
    hexes = {h.lower() for h in HEX_COLOR_RE.findall(text)}
    return hexes, text.lower()


def scan_html_artifact(
    html_path: pathlib.Path,
    *,
    ratified_hexes: set[str],
    ui_context_lower: str,
    backend: str | None,
    strict_tokens: bool,
) -> dict:
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    visible = strip_non_visible_html(raw)
    js_surfaces = extract_js_surfaces(raw)
    violations: list[dict] = []
    warnings: list[str] = []

    # 1. Demo JS dialogs (scoped to <script> bodies and inline on* handlers)
    demo_hits = sorted({m.group(0).strip() for m in DEMO_JS_RE.finditer(js_surfaces)})
    if demo_hits:
        violations.append(
            {
                "rule": "anti_slop_demo_js",
                "file": str(html_path),
                "detail": f"Demo JS dialog call(s) found: {', '.join(demo_hits)}",
            }
        )

    # 2. Emoji icons in visible HTML markup
    emoji_hits = sorted(set(EMOJI_ICON_RE.findall(visible)))
    if emoji_hits:
        violations.append(
            {
                "rule": "anti_slop_emoji_icons",
                "file": str(html_path),
                "detail": f"Emoji icon(s) found in visible markup: {' '.join(emoji_hits[:8])}",
            }
        )

    # 3. Unratified default AI indigo/violet/purple palette
    raw_lower = raw.lower()
    purple_hex_hits = [
        h for h in AI_DEFAULT_PURPLE_HEXES if h in raw_lower and h not in ratified_hexes
    ]
    purple_class_hits = []
    for m in AI_DEFAULT_PURPLE_CLASS_RE.finditer(raw):
        cls = m.group(0).lower()
        hue = cls.split("-")[1]
        if hue not in ui_context_lower:
            purple_class_hits.append(cls)
    purple_class_hits = sorted(set(purple_class_hits))
    if purple_hex_hits or purple_class_hits:
        hits = purple_hex_hits + purple_class_hits[:6]
        violations.append(
            {
                "rule": "anti_slop_default_purple",
                "file": str(html_path),
                "detail": f"Unratified default indigo/violet/purple palette hit(s): {', '.join(hits)}",
            }
        )

    # 4. Placeholder copy
    placeholder_hits = sorted({m.group(0) for m in PLACEHOLDER_COPY_RE.finditer(visible)})
    if placeholder_hits:
        violations.append(
            {
                "rule": "anti_slop_placeholder_copy",
                "file": str(html_path),
                "detail": f"Placeholder copy found: {', '.join(placeholder_hits)}",
            }
        )

    # 5. Generic bare CTA microcopy
    generic_ctas: list[str] = []
    for m in CTA_ELEMENT_RE.finditer(visible):
        inner_text = re.sub(r"<[^>]+>", " ", m.group(2))
        inner_text = html_lib.unescape(re.sub(r"\s+", " ", inner_text)).strip()
        if inner_text.lower() in GENERIC_CTA_VALUES:
            generic_ctas.append(f"<{m.group(1).lower()}>{inner_text}</{m.group(1).lower()}>")
    for m in INPUT_SUBMIT_RE.finditer(visible):
        val = html_lib.unescape(m.group(1)).strip()
        if val.lower() in GENERIC_CTA_VALUES:
            generic_ctas.append(f'<input type="submit" value="{val}">')
    if generic_ctas:
        violations.append(
            {
                "rule": "anti_slop_generic_cta",
                "file": str(html_path),
                "detail": f"Generic CTA microcopy found: {', '.join(sorted(set(generic_ctas)))}",
            }
        )

    # 6. External framework CDN in static-html-fallback mode
    if backend == "static-html-fallback":
        cdn_hits = sorted({m.group(0) for m in EXTERNAL_CDN_RE.finditer(raw)})
        if cdn_hits:
            violations.append(
                {
                    "rule": "fallback_external_cdn",
                    "file": str(html_path),
                    "detail": f"static-html-fallback must be self-contained (zero framework CDN): {', '.join(cdn_hits[:4])}",
                }
            )

    # 7. Token alignment against context/ui-context.md
    html_hexes = {h.lower() for h in HEX_COLOR_RE.findall(raw)}
    matched_tokens = sorted(ratified_hexes & html_hexes)
    token_coverage = {
        "ratified_count": len(ratified_hexes),
        "matched_count": len(matched_tokens),
        "matched": matched_tokens,
    }
    if ratified_hexes:
        ratio = len(matched_tokens) / len(ratified_hexes)
        if len(matched_tokens) == 0 or (strict_tokens and ratio < 0.5):
            violations.append(
                {
                    "rule": "token_alignment",
                    "file": str(html_path),
                    "detail": (
                        f"Matched only {len(matched_tokens)}/{len(ratified_hexes)} hex tokens "
                        "from context/ui-context.md"
                    ),
                }
            )
        elif ratio < 0.5:
            warnings.append(
                f"{html_path.name}: matched {len(matched_tokens)}/{len(ratified_hexes)} hex tokens from context/ui-context.md"
            )

    has_media_query = bool(re.search(r"@media\b", raw, re.I))
    return {
        "file": html_path.name,
        "bytes": html_path.stat().st_size,
        "has_media_query": has_media_query,
        "token_coverage": token_coverage,
        "violations": violations,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project_dir", help="Path to the SELCy project root")
    parser.add_argument("--feature", required=True, help="Feature ID, e.g. 01 or 02a")
    parser.add_argument("--note", help="Optional explicit path to design/NN-<slug>.md")
    parser.add_argument("--html", action="append", default=[], help="Optional explicit -ref.html path(s) to scan")
    parser.add_argument("--ui-context", help="Optional path to ui-context.md (defaults to context/ui-context.md)")
    parser.add_argument(
        "--strict-tokens",
        action="store_true",
        help="Fail (instead of warn) when fewer than 50% of ui-context.md hex tokens appear in -ref.html",
    )
    args = parser.parse_args()

    if not re.match(r"^\d{2}[a-z]?$", args.feature):
        print(
            f"ERROR: --feature '{args.feature}' must be zero-padded two digits with optional letter (e.g. 01 or 02a)",
            file=sys.stderr,
        )
        return 2

    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(f"ERROR: project directory not found: {project_dir}", file=sys.stderr)
        return 2

    nn = args.feature
    design_dir = project_dir / "design"
    ui_ctx_path = pathlib.Path(args.ui_context).resolve() if args.ui_context else (project_dir / "context" / "ui-context.md")
    ratified_hexes, ui_ctx_lower = extract_ui_context_tokens(ui_ctx_path)

    errors: list[str] = []
    warnings: list[str] = []
    violations: list[dict] = []

    # 1. Resolve design note
    if args.note:
        note_path = pathlib.Path(args.note)
        if not note_path.is_absolute():
            note_path = project_dir / note_path
    else:
        notes = sorted(design_dir.glob(f"{nn}-*.md")) if design_dir.is_dir() else []
        note_path = notes[0] if notes else None

    if not note_path or not note_path.is_file():
        errors.append(f"Missing design note: expected design/{nn}-*.md")
        payload = {
            "ok": False,
            "feature": nn,
            "declined": False,
            "backend": None,
            "errors": errors,
            "warnings": warnings,
            "violations": violations,
            "artifacts": [],
        }
        print(json.dumps(payload, indent=2))
        return 1

    note_text = note_path.read_text(encoding="utf-8", errors="replace")
    first_line = note_text.splitlines()[0] if note_text.splitlines() else ""
    declined = "DECLINED" in first_line

    if declined:
        warnings.append(
            f"Feature {nn} design is DECLINED — /selcy-check review has no visual reference frame."
        )
        # Guard against counterfeit boilerplate claiming gates ran inside a DECLINED note.
        if re.search(r"(?:anti-slop\s+gate\s*:\s*pass|reference\s+gate\s*:\s*pass)", note_text, re.I):
            errors.append(
                f"{note_path.name}: DECLINED note must not claim anti-slop or reference gates passed"
            )
        payload = {
            "ok": len(errors) == 0,
            "feature": nn,
            "note": note_path.name,
            "declined": True,
            "backend": "declined",
            "errors": errors,
            "warnings": warnings,
            "violations": [],
            "artifacts": [],
        }
        print(json.dumps(payload, indent=2))
        return 0 if payload["ok"] else 1

    # 2. Validate backend declaration in design note (falling back to ui-context.md with warning)
    m_backend = BACKEND_LINE_RE.search(note_text)
    backend: str | None = m_backend.group(1).lower() if m_backend else None
    if not backend and ui_ctx_path.is_file():
        m_ui_b = BACKEND_LINE_RE.search(ui_ctx_path.read_text(encoding="utf-8", errors="replace"))
        if m_ui_b:
            backend = m_ui_b.group(1).lower()
            warnings.append(
                f"{note_path.name}: missing explicit 'design backend:' line (inherited '{backend}' from ui-context.md)"
            )
    if not backend:
        errors.append(
            f"{note_path.name}: missing 'design backend:' declaration (expected one of {', '.join(VALID_BACKENDS)})"
        )
    elif backend in RETIRED_BACKENDS:
        errors.append(
            f"{note_path.name}: design backend '{backend}' is retired; migrate to open-design, open-design-windows, or static-html-fallback"
        )
    elif backend not in VALID_BACKENDS:
        errors.append(
            f"{note_path.name}: unrecognized design backend '{backend}' (expected {', '.join(VALID_BACKENDS)})"
        )

    # 3. Validate all 7 required fields in design/NN-<slug>.md
    missing_fields = [label for label, pat in REQUIRED_NOTE_FIELDS if not pat.search(note_text)]
    if missing_fields:
        errors.append(
            f"{note_path.name}: missing required design note field(s): {', '.join(missing_fields)}"
        )

    # 4. Locate and verify -ref.html files
    if args.html:
        html_paths = [
            (pathlib.Path(h) if pathlib.Path(h).is_absolute() else project_dir / h)
            for h in args.html
        ]
    else:
        html_paths = sorted(design_dir.glob(f"{nn}-*-ref.html")) if design_dir.is_dir() else []

    if not html_paths:
        errors.append(f"Missing HTML reference artifact: expected design/{nn}-*-ref.html")

    artifact_reports: list[dict] = []
    any_media_query = False
    for hp in html_paths:
        if hp.is_symlink() and not hp.exists():
            errors.append(f"Broken symlink: {hp.name} points to a missing file")
            continue
        if not hp.is_file() or hp.stat().st_size == 0:
            errors.append(f"Empty or missing HTML artifact: {hp.name}")
            continue
        rep = scan_html_artifact(
            hp,
            ratified_hexes=ratified_hexes,
            ui_context_lower=ui_ctx_lower,
            backend=backend,
            strict_tokens=args.strict_tokens,
        )
        artifact_reports.append(rep)
        any_media_query = any_media_query or rep["has_media_query"]
        violations.extend(rep["violations"])
        warnings.extend(rep["warnings"])

    # 5. Responsive check when 390px mobile breakpoint is declared in note or spec
    spec_dir = project_dir / "context" / "feature-specs"
    spec_matches = sorted(spec_dir.glob(f"{nn}-*.md")) if spec_dir.is_dir() else []
    spec_text = spec_matches[0].read_text(encoding="utf-8", errors="replace") if spec_matches else ""
    mentions_mobile = bool(re.search(r"\b390(?:px)?\b", note_text + "\n" + spec_text))
    if mentions_mobile and len(artifact_reports) == 1 and not any_media_query:
        warnings.append(
            f"Feature {nn} names 390px mobile breakpoint with a single -ref.html containing no @media query"
        )

    # 6. Screenshot presence check
    pngs = sorted(design_dir.glob(f"{nn}-*.png")) if design_dir.is_dir() else []
    screenshots_disclosed_skipped = bool(re.search(r"screenshots?\s+skipped", note_text, re.I))
    if not pngs:
        if screenshots_disclosed_skipped:
            warnings.append(f"Feature {nn}: PNG screenshots explicitly disclosed as skipped in {note_path.name}")
        else:
            errors.append(
                f"Missing PNG screenshot(s) matching design/{nn}-*.png (capture via link-design-artifact.py or disclose 'screenshots skipped' if no headless Chromium)"
            )

    for v in violations:
        errors.append(f"[{v['rule']}] {pathlib.Path(v['file']).name}: {v['detail']}")

    payload = {
        "ok": len(errors) == 0,
        "feature": nn,
        "note": note_path.name,
        "declined": False,
        "backend": backend,
        "png_count": len(pngs),
        "errors": errors,
        "warnings": warnings,
        "violations": violations,
        "artifacts": artifact_reports,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
