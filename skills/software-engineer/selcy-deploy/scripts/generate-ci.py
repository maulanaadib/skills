#!/usr/bin/env python3
"""Generate a GitHub Actions CI workflow that enforces the same SELCy gates as local runs.

Auto-detects the project stack (Node/TS, Python, Go, Rust, or generic), copies
self-contained stdlib copies of verify-gate.py and security-scan.py into
<project-dir>/scripts/selcy/ (so CI runners never depend on local agent skill dirs),
and writes .github/workflows/ci.yml triggered on main, milestone/*, and PRs to main.

Never overwrites existing workflow or CODEOWNERS files unless --force is passed.

Usage:
    python3 scripts/generate-ci.py <project-dir> [--stack auto|node|python|go|rust|generic]
                                                 [--base-branch main] [--codeowners @handle]
                                                 [--dry-run] [--force]

Stdout is always exactly one JSON object. Exit 0 on success, 1 on refusal/error, 2 on bad args.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
SKILLS_ROOT = SCRIPT_DIR.parent.parent.parent  # .../skills/
SRC_VERIFY_GATE = SKILLS_ROOT / "orchestrator" / "selcy-orchestrator" / "scripts" / "verify-gate.py"
SRC_SECURITY_SCAN = SKILLS_ROOT / "software-engineer" / "selcy-check" / "scripts" / "security-scan.py"


def detect_stack(project_dir: pathlib.Path) -> dict:
    """Inspect manifests to determine stack, package manager, and actual declared scripts."""
    pkg_json = project_dir / "package.json"
    if pkg_json.is_file():
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            pkg = {}
        scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
        if (project_dir / "pnpm-lock.yaml").is_file():
            pm, install, run_prefix = "pnpm", "pnpm install --frozen-lockfile", "pnpm run"
        elif (project_dir / "bun.lock").is_file() or (project_dir / "bun.lockb").is_file():
            pm, install, run_prefix = "bun", "bun install --frozen-lockfile", "bun run"
        elif (project_dir / "yarn.lock").is_file():
            pm, install, run_prefix = "yarn", "yarn install --frozen-lockfile", "yarn"
        else:
            pm = "npm"
            install = "npm ci" if (project_dir / "package-lock.json").is_file() else "npm install"
            run_prefix = "npm run"

        steps: list[tuple[str, str]] = []
        if "lint" in scripts:
            steps.append(("Lint", f"{run_prefix} lint"))
        for tc in ("typecheck", "type-check", "check-types"):
            if tc in scripts:
                steps.append(("Typecheck", f"{run_prefix} {tc}"))
                break
        if "test" in scripts:
            steps.append(("Tests", f"{run_prefix} test"))
        if "build" in scripts:
            steps.append(("Build", f"{run_prefix} build"))
        return {"stack": "node", "pm": pm, "install": install, "steps": steps}

    if (project_dir / "pyproject.toml").is_file() or (project_dir / "requirements.txt").is_file():
        py_text = ""
        if (project_dir / "pyproject.toml").is_file():
            py_text = (project_dir / "pyproject.toml").read_text(encoding="utf-8", errors="replace")
        has_uv = (project_dir / "uv.lock").is_file()
        has_req = (project_dir / "requirements.txt").is_file()
        install = (
            "pip install uv && uv sync --frozen"
            if has_uv
            else ("pip install -r requirements.txt" if has_req else "pip install -e .")
        )
        steps = []
        if "ruff" in py_text:
            steps.append(("Lint (ruff)", "ruff check ."))
        if "mypy" in py_text:
            steps.append(("Typecheck (mypy)", "mypy ."))
        if "pytest" in py_text or (project_dir / "tests").is_dir() or (project_dir / "test").is_dir():
            steps.append(("Tests (pytest)", "pytest"))
        return {"stack": "python", "pm": "uv" if has_uv else "pip", "install": install, "steps": steps}

    if (project_dir / "go.mod").is_file():
        return {
            "stack": "go",
            "pm": "go",
            "install": "go mod download",
            "steps": [("Vet", "go vet ./..."), ("Tests", "go test ./...")],
        }

    if (project_dir / "Cargo.toml").is_file():
        return {
            "stack": "rust",
            "pm": "cargo",
            "install": "cargo fetch --locked",
            "steps": [
                ("Format check", "cargo fmt -- --check"),
                ("Clippy", "cargo clippy --all-targets -- -D warnings"),
                ("Tests", "cargo test"),
            ],
        }

    return {"stack": "generic", "pm": "none", "install": "", "steps": []}


def render_workflow(info: dict, base_branch: str, scripts_rel: str, has_context: bool) -> str:
    lines: list[str] = [
        "name: CI",
        "",
        "on:",
        "  push:",
        f"    branches: [{base_branch}, 'milestone/*']",
        "  pull_request:",
        f"    branches: [{base_branch}]",
        "",
        "permissions:",
        "  contents: read",
        "",
        "jobs:",
        "  verify:",
        "    name: Checks, security scan, and SELCy gates",
        "    runs-on: ubuntu-latest",
        "    steps:",
        "      - uses: actions/checkout@v4",
        "",
        "      - uses: actions/setup-python@v5",
        "        with:",
        '          python-version: "3.12"',
    ]

    stack = info["stack"]
    if stack == "node":
        if info["pm"] == "pnpm":
            lines += [
                "",
                "      - uses: pnpm/action-setup@v4",
                "        with:",
                "          version: 9",
            ]
        elif info["pm"] == "bun":
            lines += ["", "      - uses: oven-sh/setup-bun@v2"]
        if info["pm"] != "bun":
            lines += [
                "",
                "      - uses: actions/setup-node@v4",
                "        with:",
                '          node-version: "22"',
                f'          cache: "{info["pm"]}"',
            ]
        lines += ["", "      - name: Install dependencies", f"        run: {info['install']}"]
    elif stack == "python":
        if info["install"]:
            lines += ["", "      - name: Install dependencies", f"        run: {info['install']}"]
    elif stack == "go":
        lines += [
            "",
            "      - uses: actions/setup-go@v5",
            "        with:",
            '          go-version-file: "go.mod"',
            "",
            "      - name: Download modules",
            f"        run: {info['install']}",
        ]
    elif stack == "rust":
        lines += [
            "",
            "      - uses: dtolnay/rust-toolchain@stable",
            "        with:",
            "          components: rustfmt, clippy",
        ]

    for step_name, cmd in info["steps"]:
        lines += ["", f"      - name: {step_name}", f"        run: {cmd}"]

    if has_context:
        lines += [
            "",
            "      - name: SELCy bundle & tracker gate",
            f"        run: python {scripts_rel}/verify-gate.py . --mode bootstrap",
        ]

    lines += [
        "",
        "      - name: SELCy secret & dependency security scan",
        f"        run: python {scripts_rel}/security-scan.py . --fail-on high",
        "",
    ]
    return "\n".join(lines)


def render_codeowners(owner: str) -> str:
    handle = owner if owner.startswith("@") else f"@{owner}"
    return "\n".join([
        "# Generated by /selcy-deploy ci — protect contracts, CI, and release line",
        f"* {handle}",
        f"/context/ {handle}",
        f"/.github/workflows/ {handle}",
        "",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", help="Path to target project root")
    ap.add_argument("--stack", choices=("auto", "node", "python", "go", "rust", "generic"), default="auto")
    ap.add_argument("--base-branch", default="main")
    ap.add_argument("--scripts-dir", default="scripts/selcy",
                    help="Relative path inside project where CI-portable copies of gate scripts are placed")
    ap.add_argument("--codeowners", help="Optional GitHub handle/team (e.g. @alice) to generate .github/CODEOWNERS")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="Overwrite existing .github/workflows/ci.yml or CODEOWNERS")
    args = ap.parse_args()

    project_dir = pathlib.Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"project dir not found: {project_dir}"}))
        return 2

    if not SRC_VERIFY_GATE.is_file() or not SRC_SECURITY_SCAN.is_file():
        print(json.dumps({"ok": False, "error": "bundled SELCy gate/security scripts missing from skill tree"}))
        return 1

    if args.stack == "auto":
        info = detect_stack(project_dir)
    else:
        detected = detect_stack(project_dir)
        info = detected if detected["stack"] == args.stack else {
            "stack": args.stack, "pm": "none", "install": "", "steps": []
        }

    scripts_rel = pathlib.PurePosixPath(args.scripts_dir.replace("\\", "/")).as_posix().strip("/")
    has_context = (project_dir / "context" / "progress-tracker.md").is_file()
    workflow_path = project_dir / ".github" / "workflows" / "ci.yml"
    codeowners_path = project_dir / ".github" / "CODEOWNERS"

    refusals: list[str] = []
    if workflow_path.exists() and not args.force:
        refusals.append(f"{workflow_path.relative_to(project_dir).as_posix()} already exists (pass --force to overwrite)")
    if args.codeowners and codeowners_path.exists() and not args.force:
        refusals.append(".github/CODEOWNERS already exists (pass --force to overwrite)")
    if refusals and not args.dry_run:
        print(json.dumps({"ok": False, "exists": True, "errors": refusals}, indent=2))
        return 1

    workflow_yml = render_workflow(info, args.base_branch, scripts_rel, has_context)
    planned_files = [
        ".github/workflows/ci.yml",
        f"{scripts_rel}/verify-gate.py",
        f"{scripts_rel}/security-scan.py",
    ]
    codeowners_txt = render_codeowners(args.codeowners) if args.codeowners else None
    if codeowners_txt:
        planned_files.append(".github/CODEOWNERS")

    if not args.dry_run:
        workflow_path.parent.mkdir(parents=True, exist_ok=True)
        workflow_path.write_text(workflow_yml, encoding="utf-8")
        dest_scripts = project_dir / scripts_rel
        dest_scripts.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC_VERIFY_GATE, dest_scripts / "verify-gate.py")
        shutil.copy2(SRC_SECURITY_SCAN, dest_scripts / "security-scan.py")
        if codeowners_txt:
            codeowners_path.write_text(codeowners_txt, encoding="utf-8")

    result = {
        "ok": True,
        "dry_run": args.dry_run,
        "stack": info["stack"],
        "package_manager": info["pm"],
        "detected_steps": [name for name, _ in info["steps"]],
        "selcy_bundle_detected": has_context,
        "files": planned_files,
        "recommended_branch_protection": {
            "branch": args.base_branch,
            "require_pull_request": True,
            "required_status_checks": ["Checks, security scan, and SELCy gates"],
            "require_codeowner_review": bool(args.codeowners),
            "block_force_push": True,
        },
        "workflow_preview": workflow_yml if args.dry_run else None,
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
