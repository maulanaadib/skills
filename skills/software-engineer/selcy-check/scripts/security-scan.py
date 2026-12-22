#!/usr/bin/env python3
"""Deterministic security scanner for SELCy projects (secrets, tracked .env, dependency audit).

Runs both inside an agent (/selcy-check security, /selcy-deploy) and in CI.
Works with zero external dependencies for secret scanning and .env hygiene, and
automatically wraps installed ecosystem auditors (npm audit, pnpm audit, pip-audit,
osv-scanner, cargo audit, gitleaks) when available on PATH.

Never prints raw secret values — every matched secret is replaced with <REDACTED>.
Intentional doc examples or synthetic test fixtures can carry an inline `selcy-ignore-secret` marker.

Usage:
    python3 scripts/security-scan.py <project-dir> [--skip-dep-audit] [--builtin-only]
                                                   [--fail-on medium|high|critical]
                                                   [--write-check-md docs/CHECK.md]

Exit codes:
    0 = no blocking security findings
    1 = blocking findings (leaked secret, tracked .env file, or dep vuln >= threshold)
    2 = invalid arguments or missing project directory
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    "dist", "build", ".next", ".nuxt", ".svelte-kit", "out", "coverage", "target",
    ".turbo", ".cache", "vendor",
}

SKIP_FILENAMES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
    "poetry.lock", "uv.lock", "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf", ".zip", ".tar",
    ".gz", ".7z", ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mp3", ".wav", ".wasm",
    ".exe", ".dll", ".so", ".dylib", ".pyc", ".db", ".sqlite", ".sqlite3",
}

MAX_FILE_BYTES = 512 * 1024

PLACEHOLDER_RE = re.compile(
    r"(?:example|sample|dummy|fake|test[-_]?key|placeholder|changeme|replace[-_]?me|"
    r"your[-_]?|redacted|localhost|127\.0\.0\.1|000000|xxxxxx|\*{4,}|<[^>]+>|\$\{[^}]+\})",
    re.I,
)

# High-signal secret patterns. Group 1 (when present) is the sensitive value to redact.
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws-access-key", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    ("github-pat", re.compile(r"\b(ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("stripe-live-key", re.compile(r"\b(sk_live_[0-9a-zA-Z]{20,}|rk_live_[0-9a-zA-Z]{20,})\b")),
    ("anthropic-api-key", re.compile(r"\b(sk-ant-api\d{2}-[A-Za-z0-9_-]{20,})\b")),
    ("openai-api-key", re.compile(r"\b(sk-(?:proj-)?[A-Za-z0-9_-]{32,})\b")),
    ("google-api-key", re.compile(r"\b(AIza[0-9A-Za-z\-_]{35})\b")),
    ("slack-token", re.compile(r"\b(xox[baprs]-[0-9A-Za-z-]{10,})\b")),
    ("private-key-pem", re.compile(r"(-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----)")),
    ("db-url-with-password", re.compile(
        r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^:\s/@]+:([^@\s]{6,})@[^\s\"']+"
    )),
    ("hardcoded-secret-assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|api[_-]?secret|client[_-]?secret|jwt[_-]?secret|"
        r"auth[_-]?token|access[_-]?token|private[_-]?key|db[_-]?password|database[_-]?password|"
        r"signing[_-]?secret|webhook[_-]?secret)\b\s*[:=]\s*[\"']([A-Za-z0-9/+_=.\-]{16,})[\"']"
    )),
]

SEV_RANK = {"low": 1, "moderate": 2, "medium": 2, "high": 3, "critical": 4}


def is_example_file(path: pathlib.Path) -> bool:
    name = path.name.lower()
    return any(tok in name for tok in (".example", ".sample", ".template", ".dist"))


def scan_builtin_secrets(project_dir: pathlib.Path) -> list[dict]:
    findings: list[dict] = []
    for path in sorted(project_dir.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(project_dir).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if path.name in SKIP_FILENAMES or path.suffix.lower() in BINARY_EXTENSIONS:
            continue
        if is_example_file(path):
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        rel = path.relative_to(project_dir).as_posix()
        for lineno, line in enumerate(text.splitlines(), start=1):
            if "selcy-ignore-secret" in line:
                continue
            for rule, rx in SECRET_PATTERNS:
                m = rx.search(line)
                if not m:
                    continue
                secret_val = m.group(1) if m.lastindex else m.group(0)
                # Ignore placeholders on generic/URL rules; exact vendor prefixes still flag unless clearly placeholder
                if rule in ("hardcoded-secret-assignment", "db-url-with-password") and PLACEHOLDER_RE.search(secret_val):
                    continue
                if rule == "openai-api-key" and PLACEHOLDER_RE.search(line):
                    continue
                redacted = line.replace(secret_val, "<REDACTED>").strip()
                if len(redacted) > 140:
                    redacted = redacted[:137] + "..."
                findings.append({
                    "source": "builtin",
                    "rule": rule,
                    "file": rel,
                    "line": lineno,
                    "snippet": redacted,
                })
                break
    return findings


def scan_gitleaks(project_dir: pathlib.Path) -> tuple[list[dict], str]:
    exe = shutil.which("gitleaks")
    if not exe:
        return [], "gitleaks not installed (builtin scanner ran)"
    try:
        p = subprocess.run(
            [exe, "detect", "--no-git", "--source", str(project_dir),
             "--report-format", "json", "--report-path", "-", "--no-banner", "--redact"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [], f"gitleaks failed: {exc}"
    if p.returncode == 0:
        return [], "gitleaks passed (0 findings)"
    findings: list[dict] = []
    try:
        raw = json.loads(p.stdout or "[]")
        for row in raw if isinstance(raw, list) else []:
            findings.append({
                "source": "gitleaks",
                "rule": str(row.get("RuleID") or "gitleaks"),
                "file": str(row.get("File") or ""),
                "line": int(row.get("StartLine") or 0),
                "snippet": "<REDACTED>",
            })
    except json.JSONDecodeError:
        return [], f"gitleaks exited {p.returncode} with non-JSON output"
    return findings, f"gitleaks found {len(findings)} issue(s)"


def check_tracked_env_files(project_dir: pathlib.Path) -> tuple[list[str], list[str]]:
    """Detect real .env files tracked in git and missing .gitignore rules."""
    tracked: list[str] = []
    warnings: list[str] = []
    if (project_dir / ".git").exists():
        try:
            p = subprocess.run(
                ["git", "ls-files"], cwd=project_dir, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            if p.returncode == 0:
                for rel in p.stdout.splitlines():
                    name = pathlib.PurePosixPath(rel).name.lower()
                    if is_example_file(pathlib.Path(name)):
                        continue
                    if name == ".env" or name.startswith(".env."):
                        tracked.append(rel)
                    elif name.endswith(".env"):
                        warnings.append(
                            f"Tracked non-standard env file '{rel}' — confirm it holds only non-production test values "
                            "(or replace secrets with env placeholders / inline 'selcy-ignore-secret')"
                        )
        except (OSError, subprocess.TimeoutExpired):
            pass

    gi = project_dir / ".gitignore"
    if not gi.is_file():
        warnings.append("No .gitignore found at project root; ensure .env files cannot be committed")
    else:
        gi_text = gi.read_text(encoding="utf-8", errors="replace")
        if ".env" not in gi_text:
            warnings.append(".gitignore does not mention '.env'; add '.env' and '.env.*' (except '.env.example')")
    return tracked, warnings


def run_dep_audits(project_dir: pathlib.Path, threshold: str) -> list[dict]:
    """Run ecosystem dependency auditors when lockfiles and CLIs are present."""
    min_rank = SEV_RANK[threshold]
    results: list[dict] = []

    def _run_cmd(cmd: list[str]) -> subprocess.CompletedProcess | None:
        exe = shutil.which(cmd[0])
        if not exe:
            return None
        real = [exe] + cmd[1:]
        if exe.lower().endswith(".ps1"):
            real = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", exe] + cmd[1:]
        return subprocess.run(
            real, cwd=project_dir, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=180, stdin=subprocess.DEVNULL,
        )

    # Node: npm / pnpm
    if (project_dir / "package-lock.json").is_file():
        proc = _run_cmd(["npm", "audit", "--json"])
        if proc is None:
            results.append({"ecosystem": "npm", "status": "skipped", "reason": "npm not on PATH"})
        else:
            try:
                doc = json.loads(proc.stdout or "{}")
                vulns = (doc.get("metadata") or {}).get("vulnerabilities") or {}
                blocking = sum(int(vulns.get(k) or 0) for k, r in SEV_RANK.items() if r >= min_rank)
                results.append({
                    "ecosystem": "npm",
                    "status": "fail" if blocking > 0 else "pass",
                    "blocking_count": blocking,
                    "vulnerabilities": vulns,
                })
            except json.JSONDecodeError:
                results.append({"ecosystem": "npm", "status": "skipped",
                                "reason": f"npm audit returned non-JSON (exit {proc.returncode})"})
    elif (project_dir / "pnpm-lock.yaml").is_file():
        proc = _run_cmd(["pnpm", "audit", "--json"])
        if proc is None:
            results.append({"ecosystem": "pnpm", "status": "skipped", "reason": "pnpm not on PATH"})
        else:
            try:
                doc = json.loads(proc.stdout or "{}")
                vulns = (doc.get("metadata") or {}).get("vulnerabilities") or {}
                blocking = sum(int(vulns.get(k) or 0) for k, r in SEV_RANK.items() if r >= min_rank)
                results.append({
                    "ecosystem": "pnpm",
                    "status": "fail" if blocking > 0 else "pass",
                    "blocking_count": blocking,
                    "vulnerabilities": vulns,
                })
            except json.JSONDecodeError:
                results.append({"ecosystem": "pnpm", "status": "skipped",
                                "reason": f"pnpm audit returned non-JSON (exit {proc.returncode})"})

    # Python: pip-audit
    py_markers = ("requirements.txt", "pyproject.toml", "poetry.lock", "uv.lock")
    if any((project_dir / m).is_file() for m in py_markers):
        req = project_dir / "requirements.txt"
        cmd = ["pip-audit", "--format", "json"] + (["-r", str(req)] if req.is_file() else [])
        proc = _run_cmd(cmd)
        if proc is None:
            results.append({"ecosystem": "python", "status": "skipped", "reason": "pip-audit not on PATH"})
        else:
            try:
                doc = json.loads(proc.stdout or "{}")
                deps = doc.get("dependencies") if isinstance(doc, dict) else doc
                vuln_count = sum(len(d.get("vulns") or []) for d in (deps or []) if isinstance(d, dict))
                results.append({
                    "ecosystem": "python",
                    "status": "fail" if vuln_count > 0 else "pass",
                    "blocking_count": vuln_count,
                })
            except json.JSONDecodeError:
                results.append({"ecosystem": "python", "status": "skipped",
                                "reason": f"pip-audit returned non-JSON (exit {proc.returncode})"})

    # Rust: cargo audit
    if (project_dir / "Cargo.lock").is_file():
        proc = _run_cmd(["cargo", "audit", "--json"])
        if proc is None:
            results.append({"ecosystem": "rust", "status": "skipped", "reason": "cargo not on PATH"})
        else:
            try:
                doc = json.loads(proc.stdout or "{}")
                count = int((doc.get("vulnerabilities") or {}).get("count") or 0)
                results.append({"ecosystem": "rust", "status": "fail" if count > 0 else "pass",
                                "blocking_count": count})
            except json.JSONDecodeError:
                results.append({"ecosystem": "rust", "status": "skipped", "reason": "cargo audit unavailable"})

    # Universal fallback: osv-scanner
    if not results and any((project_dir / f).is_file() for f in SKIP_FILENAMES):
        proc = _run_cmd(["osv-scanner", "scan", "--format", "json", "-r", str(project_dir)])
        if proc is None:
            results.append({"ecosystem": "lockfile", "status": "skipped",
                            "reason": "no ecosystem auditor or osv-scanner installed on PATH"})
        else:
            try:
                doc = json.loads(proc.stdout or "{}")
                count = sum(len(p.get("vulnerabilities") or [])
                            for r in (doc.get("results") or [])
                            for p in (r.get("packages") or []))
                results.append({"ecosystem": "osv-scanner", "status": "fail" if count > 0 else "pass",
                                "blocking_count": count})
            except json.JSONDecodeError:
                results.append({"ecosystem": "osv-scanner", "status": "skipped", "reason": "non-JSON output"})

    return results


def append_check_md(check_md: pathlib.Path, report: dict) -> None:
    check_md.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    verdict = "PASS" if report["ok"] else "FAIL"
    audits = ", ".join(f"{d['ecosystem']}={d['status']}" for d in report["dep_audits"]) or "none"
    block = [
        "",
        f"## Security Scan Evidence ({ts})",
        "",
        f"- **Verdict:** {verdict}",
        f"- **Secret findings:** {len(report['secrets'])} (all values `<REDACTED>`)",
        f"- **Tracked `.env` files:** {len(report['tracked_env_files'])}",
        f"- **Dependency audits:** {audits}",
    ]
    for s in report["secrets"][:20]:
        block.append(f"  - `{s['file']}:{s['line']}` [{s['rule']}] `{s['snippet']}`")
    for env_f in report["tracked_env_files"]:
        block.append(f"  - tracked env file: `{env_f}`")
    with check_md.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(block) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", help="Path to the project root to scan")
    ap.add_argument("--skip-dep-audit", action="store_true", help="Skip external/network dependency audit tools")
    ap.add_argument("--builtin-only", action="store_true", help="Do not invoke external gitleaks even if installed")
    ap.add_argument("--fail-on", choices=("medium", "high", "critical"), default="high")
    ap.add_argument("--write-check-md", help="Append redacted scan evidence to this markdown file (e.g. docs/CHECK.md)")
    args = ap.parse_args()

    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"project dir not found: {project_dir}"}))
        return 2

    secrets = scan_builtin_secrets(project_dir)
    warnings: list[str] = []
    if not args.builtin_only:
        gl_findings, gl_note = scan_gitleaks(project_dir)
        seen = {(s["file"], s["line"], s["rule"]) for s in secrets}
        for item in gl_findings:
            key = (item["file"], item["line"], item["rule"])
            if key not in seen:
                secrets.append(item)
                seen.add(key)
        if "not installed" in gl_note:
            warnings.append(gl_note)

    tracked_env, env_warnings = check_tracked_env_files(project_dir)
    warnings.extend(env_warnings)

    dep_audits: list[dict] = []
    if args.skip_dep_audit:
        dep_audits.append({"ecosystem": "all", "status": "skipped", "reason": "--skip-dep-audit"})
    else:
        dep_audits = run_dep_audits(project_dir, args.fail_on)

    dep_failed = any(d.get("status") == "fail" for d in dep_audits)
    ok = (len(secrets) == 0) and (len(tracked_env) == 0) and (not dep_failed)

    report = {
        "ok": ok,
        "project": project_dir.name,
        "fail_on": args.fail_on,
        "secrets": secrets,
        "tracked_env_files": tracked_env,
        "dep_audits": dep_audits,
        "warnings": warnings,
    }
    if args.write_check_md:
        target = pathlib.Path(args.write_check_md)
        if not target.is_absolute():
            target = project_dir / target
        append_check_md(target, report)
        report["check_md_updated"] = str(target)

    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
