#!/usr/bin/env python3
"""Deterministic unit tests for SELCy mechanical scripts.

Tests runner.py (prompt rendering, argv, output extraction across all 5 adapters),
verify-gate.py (bootstrap, pre-build, post-build, DoD, hallucinated commits,
contract forgery), benchmark_collect.py, and milestone-git.py (when present).

Uses Python's standard library unittest only (zero external deps, runs in CI).

Usage:
    python tools/test_scripts.py
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
ORCH_SCRIPTS = REPO_ROOT / "skills" / "orchestrator" / "selcy-orchestrator" / "scripts"
RUNNER_PY = ORCH_SCRIPTS / "runner.py"
VERIFY_GATE_PY = ORCH_SCRIPTS / "verify-gate.py"
MILESTONE_GIT_PY = ORCH_SCRIPTS / "milestone-git.py"
WAVE_PLAN_PY = ORCH_SCRIPTS / "wave-plan.py"
ORCH_STATE_PY = ORCH_SCRIPTS / "orch-state.py"
SECURITY_SCAN_PY = REPO_ROOT / "skills" / "software-engineer" / "selcy-check" / "scripts" / "security-scan.py"
GENERATE_CI_PY = REPO_ROOT / "skills" / "software-engineer" / "selcy-deploy" / "scripts" / "generate-ci.py"
LINK_DESIGN_PY = REPO_ROOT / "skills" / "software-engineer" / "selcy-design" / "scripts" / "link-design-artifact.py"
CHECK_DESIGN_PY = REPO_ROOT / "skills" / "software-engineer" / "selcy-design" / "scripts" / "check-design-artifact.py"
CODEBASE_MAP_PY = REPO_ROOT / "skills" / "software-engineer" / "selcy-implement" / "scripts" / "codebase-map.py"
BENCHMARK_PY = REPO_ROOT / "tools" / "benchmark_collect.py"


def load_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_py(script: pathlib.Path, *args: str, cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=cwd or REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def git(cwd: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=30,
    )


def init_git_repo(root: pathlib.Path) -> None:
    git(root, "init", "-b", "main")
    git(root, "config", "user.email", "test@selcy.local")
    git(root, "config", "user.name", "SELCy Test")


def write_tracker(root: pathlib.Path, *, completed: str = "", next_up: str = "- `01-auth`",
                  goal: str = "01-auth", models: str = "build: claude-sonnet\nreview: gemini-pro\n",
                  design: str = "", extra_manifest: str = "",
                  session_notes: str = "- seeded for unit test") -> None:
    text = f"""# Progress Tracker

## Current Phase

Build

## Current Goal

{goal}

## Models

{models}
{f"## Design\n\n{design}\n" if design else ""}
## Completed

{completed}

## In Progress

None.

## Next Up

{next_up}

## Open Questions

None.

## Architecture Decisions

None.

## Session Notes

{session_notes}

## Context Bundle State

_`context/testing-standards.md` — exists — `/selcy-sdd`_
_`context/feature-specs/` — exists — `/selcy-sdd`_
_`context/debt.md` — will appear when used — `/selcy-debt`_
{extra_manifest}
"""
    (root / "context").mkdir(parents=True, exist_ok=True)
    (root / "context" / "progress-tracker.md").write_text(text, encoding="utf-8")


def write_min_project(root: pathlib.Path, *, with_git: bool = True, dod_items: int = 2,
                      design_ref: bool = False) -> None:
    (root / "context" / "feature-specs").mkdir(parents=True, exist_ok=True)
    dod_lines = "\n".join(f"- [ ] Standing item {i + 1}" for i in range(dod_items))
    (root / "context" / "testing-standards.md").write_text(
        f"# Testing Standards\n\n## Definition of Done\n\n{dod_lines or 'Prose only.'}\n",
        encoding="utf-8",
    )
    spec_text = "# 01 Auth\n\n## Goal\n\nLogin.\n\n## Check When Done\n\n- `npm test`\n"
    if design_ref:
        spec_text += "\n## Design Reference\n\n`design/01-auth.md`\n"
    (root / "context" / "feature-specs" / "01-auth.md").write_text(spec_text, encoding="utf-8")
    write_tracker(root)
    if with_git:
        init_git_repo(root)
        git(root, "add", "-A")
        git(root, "commit", "-m", "chore: seed bundle")


class TestRunnerAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.runner = load_module("selcy_runner", RUNNER_PY)

    def _ns(self, adapter: str, action: str = "spawn", **kw) -> argparse.Namespace:
        defaults = dict(adapter=adapter, action=action, skill="selcy-implement", args="04",
                        prompt=None, title="proj-04-auth", model="m-test", session=None)
        defaults.update(kw)
        return argparse.Namespace(**defaults)

    def test_render_prompt_prefixes(self) -> None:
        expected = {
            "opencode": "@selcy-implement 04",
            "claude": "/selcy-implement 04",
            "codex": "$selcy-implement 04",
            "agy": "/selcy-implement 04",
            "gemini": "/selcy-implement 04",
        }
        for adapter, want in expected.items():
            self.assertEqual(self.runner.render_prompt(adapter, "selcy-implement", "04", None), want)
        self.assertEqual(self.runner.render_prompt("claude", None, None, "echo ready"), "echo ready")

    def test_build_argv_spawn_and_resume_all_adapters(self) -> None:
        for adapter in ("opencode", "claude", "codex", "agy", "gemini"):
            prompt = self.runner.render_prompt(adapter, "selcy-implement", "04", None)
            sp = self.runner.build_argv(self._ns(adapter, "spawn"), prompt)
            self.assertEqual(sp[0], adapter)
            self.assertIn(prompt, sp)

            rs = self.runner.build_argv(self._ns(adapter, "resume", session="sid-123"), prompt)
            self.assertIn("sid-123", rs)

        oc_agent = self.runner.build_argv(self._ns("opencode", "spawn", agent="build"), "@selcy-implement 04")
        self.assertIn("--agent", oc_agent)
        self.assertIn("build", oc_agent)

        with self.assertRaises(SystemExit):
            self.runner.build_argv(self._ns("claude", "resume", session=None), "/selcy-debug")

    def test_extract_opencode_ndjson_fixture(self) -> None:
        fixture = "\n".join([
            json.dumps({"type": "step_start", "sessionID": "ses_abc123", "part": {"type": "step-start"}}),
            json.dumps({"type": "text", "sessionID": "ses_abc123", "part": {"type": "text", "text": "hello "}}),
            json.dumps({"type": "text", "sessionID": "ses_abc123", "part": {"type": "text", "text": "world"}}),
            json.dumps({"type": "step_finish", "sessionID": "ses_abc123", "part": {
                "type": "step-finish", "cost": 0.0125,
                "tokens": {"input": 1000, "output": 50, "reasoning": 10, "cache": {"read": 500, "write": 20}},
            }}),
        ])
        info = self.runner.extract(self._ns("opencode"), fixture, REPO_ROOT)
        self.assertEqual(info["session_id"], "ses_abc123")
        self.assertEqual(info["session_id_source"], "json.sessionID")
        self.assertEqual(info["result"], "hello world")
        self.assertAlmostEqual(info["cost_usd"], 0.0125)
        self.assertEqual(info["usage"]["input_tokens"], 1000)
        self.assertEqual(info["usage"]["cache_read_tokens"], 500)

    def test_extract_agy_json_fixture(self) -> None:
        fixture = json.dumps({
            "conversation_id": "8f4605d8-7805-4bed-8a76-db3eafb0ecf3",
            "status": "SUCCESS",
            "response": "ok\n",
            "usage": {"input_tokens": 14056, "output_tokens": 29, "total_tokens": 14085},
        })
        info = self.runner.extract(self._ns("agy"), fixture, REPO_ROOT)
        self.assertEqual(info["session_id"], "8f4605d8-7805-4bed-8a76-db3eafb0ecf3")
        self.assertEqual(info["session_id_source"], "output.conversation_id")
        self.assertEqual(info["result"], "ok")
        self.assertEqual(info["usage"]["total_tokens"], 14085)

    def test_extract_claude_codex_gemini_fixtures(self) -> None:
        claude_out = json.dumps({"session_id": "c-1", "result": "done", "total_cost_usd": 0.04})
        c = self.runner.extract(self._ns("claude"), claude_out, REPO_ROOT)
        self.assertEqual((c["session_id"], c["result"], c["cost_usd"]), ("c-1", "done", 0.04))

        codex_out = "\n".join([
            json.dumps({"type": "thread.started", "thread_id": "thr-9"}),
            json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "built it"}}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 200, "output_tokens": 40}}),
        ])
        x = self.runner.extract(self._ns("codex"), codex_out, REPO_ROOT)
        self.assertEqual((x["session_id"], x["result"]), ("thr-9", "built it"))
        self.assertEqual(x["usage"]["output_tokens"], 40)

        gemini_out = json.dumps({
            "session_id": "gem-7", "response": "ready\n",
            "stats": {"inputTokens": 14, "outputTokens": 32, "totalTokens": 46},
        })
        g = self.runner.extract(self._ns("gemini"), gemini_out, REPO_ROOT)
        self.assertEqual((g["session_id"], g["result"]), ("gem-7", "ready"))
        self.assertEqual(g["usage"]["totalTokens"], 46)

    def test_cli_dry_run_all_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            for adapter in ("opencode", "claude", "codex", "agy", "gemini"):
                p = run_py(RUNNER_PY, adapter, "spawn", "--project-dir", td,
                           "--skill", "selcy-sync", "--dry-run")
                self.assertEqual(p.returncode, 0, p.stderr)
                doc = json.loads(p.stdout)
                self.assertTrue(doc["ok"])
                self.assertTrue(doc["dry_run"])

    def test_timeout_kills_child_and_recovers_session_id(self) -> None:
        """Regression test from Round 3 benchmark: timeout must preserve partial stdout session_id."""
        with tempfile.TemporaryDirectory() as td:
            helper = pathlib.Path(td) / "slow_mock.py"
            helper.write_text(
                'import json, sys, time\n'
                'print(json.dumps({"type":"step_start","sessionID":"ses_timeout123"}), flush=True)\n'
                'time.sleep(10)\n',
                encoding="utf-8",
            )
            code = (
                "import importlib.util, sys\n"
                f"spec = importlib.util.spec_from_file_location('r', r'{RUNNER_PY}')\n"
                "r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)\n"
                f"r.resolve_exe = lambda argv: [sys.executable, r'{helper}']\n"
                f"sys.argv = ['runner.py','opencode','spawn','--project-dir',r'{td}','--prompt','hi','--timeout','1']\n"
                "sys.exit(r.main())\n"
            )
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=20)
            self.assertEqual(p.returncode, 124)
            doc = json.loads(p.stdout)
            self.assertFalse(doc["ok"])
            self.assertEqual(doc["exit_code"], 124)
            self.assertEqual(doc["session_id"], "ses_timeout123")
            self.assertEqual(doc["session_id_source"], "json.sessionID")


class TestVerifyGate(unittest.TestCase):
    def test_bootstrap_passes_and_catches_missing_manifest_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root)
            p = run_py(VERIFY_GATE_PY, td, "--mode", "bootstrap")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(json.loads(p.stdout)["ok"])

            (root / "context" / "testing-standards.md").unlink()
            p2 = run_py(VERIFY_GATE_PY, td, "--mode", "bootstrap")
            self.assertEqual(p2.returncode, 1)
            errs = json.loads(p2.stdout)["errors"]
            self.assertTrue(any("Manifest mismatch" in e for e in errs))

    def test_pre_build_catches_stale_and_missing_design(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, design_ref=True)
            p = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p.returncode, 1)
            errs = json.loads(p.stdout)["errors"]
            self.assertTrue(any("Design gate" in e for e in errs))

            (root / "design").mkdir()
            (root / "design" / "01-auth.md").write_text("DECLINED — design skipped\n", encoding="utf-8")
            write_tracker(root, design="- feature 01 designed (declined)")
            p2 = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p2.returncode, 0, p2.stdout)

    def test_post_build_dod_forgery_and_hallucinated_commit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=2)
            (root / "context" / ".reviews").mkdir(parents=True)
            (root / "context" / ".reviews" / "01-auth.md").write_text(
                "## Findings\n\n[Spec] no findings\n\n## Definition of Done\n\n"
                "- [x] Standing item 1\n- [n/a: no schema] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): auth")
            git(root, "tag", "feat-01")
            sha = git(root, "rev-parse", "HEAD").stdout.strip()

            p_ok = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01",
                          "--claimed-commit", sha)
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)

            # Hallucinated commit SHA must fail
            p_bad_sha = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01",
                               "--claimed-commit", "deadbeef00000000")
            self.assertEqual(p_bad_sha.returncode, 1)
            self.assertTrue(any("Hallucinated commit" in e for e in json.loads(p_bad_sha.stdout)["errors"]))

            # Unanswered DoD item must fail
            (root / "context" / ".reviews" / "01-auth.md").write_text(
                "## Definition of Done\n\n- [x] Standing item 1\n- [ ] Standing item 2\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "test: leave dod open")
            p_dod = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_dod.returncode, 1)
            self.assertTrue(any("DoD gate" in e for e in json.loads(p_dod.stdout)["errors"]))

            # Dirty context/ file must trigger contract forgery detection
            (root / "context" / "testing-standards.md").write_text("tampered\n", encoding="utf-8")
            p_forge = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_forge.returncode, 1)
            self.assertTrue(any("forgery" in e.lower() for e in json.loads(p_forge.stdout)["errors"]))

    def test_post_build_rejects_same_model_reviewer_unless_explicit(self) -> None:
        """v2.0.2 governance gate: Reviewer-Model matching build: model must fail unless --allow-same-model-review."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=2)
            (root / "context" / ".reviews").mkdir(parents=True)
            (root / "context" / ".reviews" / "01-auth.md").write_text(
                "**Reviewer-Model:** claude-sonnet\n\n## Findings\n\n[Spec] no findings\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [x] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                completed="- `01-auth` — done",
                models="build: claude-sonnet\nreview: gemini-pro\n",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): same-model review test")
            git(root, "tag", "feat-01")

            p_fail = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_fail.returncode, 1)
            self.assertTrue(any("same-model review" in e.lower() or "build model" in e.lower() for e in json.loads(p_fail.stdout)["errors"]))

            p_allow = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01", "--allow-same-model-review"
            )
            self.assertEqual(p_allow.returncode, 0, p_allow.stdout)
            self.assertTrue(any("single-model review" in w.lower() for w in json.loads(p_allow.stdout)["warnings"]))

    def test_post_build_rejects_unresolved_blocks_close_even_with_ticked_dod(self) -> None:
        """v2.1.0 gate: open blocks-close findings must fail post-build even if DoD boxes are checked."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=2)
            (root / "context" / ".reviews").mkdir(parents=True)
            rev = root / "context" / ".reviews" / "01-auth.md"
            rev.write_text(
                "**Reviewer-Model:** gemini-pro\n\n"
                "### Blocks close\n\n"
                "1. **Hidden CSV button** — `public/index.html:15`.\n"
                "   - **Status: OPEN — NOT RESOLVED.**\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [x] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): open blocker")
            git(root, "tag", "feat-01")

            p_fail = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_fail.returncode, 1)
            self.assertTrue(any("blocks-close" in e.lower() for e in json.loads(p_fail.stdout)["errors"]))

            rev.write_text(
                "**Reviewer-Model:** gemini-pro\n\n"
                "### Blocks close\n\n"
                "1. **Hidden CSV button (fixed)** — `public/index.html:15`.\n"
                "   - **Status: RESOLVED.**\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [x] Standing item 2\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "fix(01): mark blocker resolved")
            p_ok = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)

    def test_blast_radius_without_testing_standards_enforces_blockers_and_reviewer_model(self) -> None:
        """v2.1.2 gate: blast-radius repos omitting testing-standards.md still enforce blockers & Reviewer-Model."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=0)
            (root / "context" / "testing-standards.md").unlink()
            (root / "context" / ".reviews").mkdir(parents=True)
            rev = root / "context" / ".reviews" / "milestone-m2.md"
            rev.write_text(
                "Reviewer-Model: claude-sonnet\n\n"
                "### blocks close\n\n"
                "1. **Broken v1 test** — `src/admin/routes.js:45`.\n\n"
                "## Definition of Done\n\n- [x] Change spec item 1\n",
                encoding="utf-8",
            )
            tracker = root / "context" / "progress-tracker.md"
            tracker.write_text(
                "# Progress Tracker\n\n## Current Phase\n\nBuild\n\n## Current Goal\n\n01-auth\n\n"
                "## Models\n\nbuild: claude-sonnet\nreview: gemini-pro\n\n"
                "## Completed\n\n- `01-auth` — done\n\n## In Progress\n\nNone.\n\n## Next Up\n\nNone.\n\n"
                "## Open Questions\n\nNone.\n\n## Architecture Decisions\n\nNone.\n\n"
                "## Session Notes\n\n- blast-radius test\n\n## Context Bundle State\n\n"
                "_`context/feature-specs/` — exists — `/selcy-sdd change`_\n"
                "_`context/.reviews/` — exists — `/selcy-check review`_\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): blast-radius review with blocker")
            git(root, "tag", "feat-01")

            p_fail = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01",
                "--review-scope", "milestone", "--milestone", "m2",
            )
            self.assertEqual(p_fail.returncode, 1)
            errs = json.loads(p_fail.stdout)["errors"]
            self.assertTrue(any("blocks-close" in e.lower() for e in errs), errs)
            self.assertTrue(any("build model" in e.lower() for e in errs), errs)

            rev.write_text(
                "Reviewer-Model: gemini-pro\n\n"
                "### blocks close\n\nNone. No finding reaches blocks-close severity.\n\n"
                "### should fix\n\nNone carried forward.\n\n"
                "### nit\n\n1. **[standards]** minor cleanup.\n\n"
                "## Definition of Done\n\n- [x] Change spec item 1\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "fix(01): distinct reviewer clean review")
            p_ok = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01",
                "--review-scope", "milestone", "--milestone", "m2",
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)

    def test_seed_commit_and_anti_wipe_deletion_gates(self) -> None:
        """v2.4.1 anti-wipe gates: enforce seed commit before 00-project-setup and block uncommitted/committed deletions of protected files."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            init_git_repo(root)
            (root / "context" / "feature-specs").mkdir(parents=True)
            (root / "docs").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "AGENTS.md").write_text("<!-- generated by /selcy-sdd -->\n# AGENTS\n", encoding="utf-8")
            (root / "docs" / "prd.md").write_text("# PRD\n\nDemo product.\n", encoding="utf-8")
            (root / "context" / "testing-standards.md").write_text(
                "# Testing Standards\n\n## Definition of Done\n\n- [ ] Tests pass\n", encoding="utf-8"
            )
            (root / "context" / "feature-specs" / "00-project-setup.md").write_text(
                "# 00 Project Setup\n\n## Goal\n\nScaffold safely.\n", encoding="utf-8"
            )
            (root / "context" / "feature-specs" / "01-auth.md").write_text(
                "# 01 Auth\n\n## Goal\n\nLogin.\n", encoding="utf-8"
            )
            (root / "design" / "01-auth.md").write_text("# Design 01\n", encoding="utf-8")
            write_tracker(root, goal="00-project-setup", next_up="- `00-project-setup`\n- `01-auth`")

            # 1. Before any git commit -> bootstrap & pre-build --feature 00 MUST fail Seed commit gate
            p_nocommit = run_py(VERIFY_GATE_PY, td, "--mode", "bootstrap")
            self.assertEqual(p_nocommit.returncode, 1)
            self.assertTrue(
                any("Seed commit gate" in e for e in json.loads(p_nocommit.stdout)["errors"]),
                p_nocommit.stdout,
            )

            # 2. Partial commit (missing AGENTS.md, 01-auth.md, docs/prd.md) -> pre-build --feature 00 MUST still fail
            git(root, "add", "context/progress-tracker.md", "context/testing-standards.md", "context/feature-specs/00-project-setup.md")
            git(root, "commit", "-m", "chore: partial seed")
            p_partial = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "00")
            self.assertEqual(p_partial.returncode, 1)
            errs_partial = json.loads(p_partial.stdout)["errors"]
            self.assertTrue(any("AGENTS.md" in e for e in errs_partial), errs_partial)
            self.assertTrue(any("01-auth.md" in e and "docs/prd.md" in e for e in errs_partial), errs_partial)

            # 3. Full seed commit -> bootstrap & pre-build --feature 00 PASS
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: seed SELCy context bundle")
            seed_sha = git(root, "rev-parse", "HEAD").stdout.strip()
            self.assertEqual(run_py(VERIFY_GATE_PY, td, "--mode", "bootstrap").returncode, 0)
            self.assertEqual(run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "00").returncode, 0)

            # 4. Clean 00-project-setup commit passes post-build
            (root / "app.js").write_text("console.log('ok');\n", encoding="utf-8")
            write_tracker(root, completed="- `00-project-setup` — done", next_up="- `01-auth`")
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(00): safe project setup")
            git(root, "tag", "feat-00")
            self.assertEqual(
                run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer").returncode,
                0,
            )

            # 5. Uncommitted wipe of AGENTS.md -> post-build catches uncommitted anti-wipe deletion
            (root / "AGENTS.md").unlink()
            p_dirty_del = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer"
            )
            self.assertEqual(p_dirty_del.returncode, 1)
            errs_dirty = json.loads(p_dirty_del.stdout)["errors"]
            self.assertTrue(
                any("Contract anti-wipe gate" in e and "AGENTS.md" in e for e in errs_dirty),
                errs_dirty,
            )

            # 6. Committed wipe of AGENTS.md, 01-auth.md, design/01-auth.md, docs/prd.md -> caught even when context/feature-specs/ dir still exists
            (root / "context" / "feature-specs" / "01-auth.md").unlink()
            (root / "design" / "01-auth.md").unlink()
            (root / "docs" / "prd.md").unlink()
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(00): rogue overwrite wiped protected files")
            p_wiped = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer"
            )
            self.assertEqual(p_wiped.returncode, 1)
            errs_wiped = json.loads(p_wiped.stdout)["errors"]
            wipe_msgs = [e for e in errs_wiped if "Contract anti-wipe gate" in e]
            self.assertTrue(wipe_msgs, errs_wiped)
            for protected in ("AGENTS.md", "context/feature-specs/01-auth.md", "design/01-auth.md", "docs/prd.md"):
                self.assertIn(protected, wipe_msgs[0])

            # 7. Multi-commit wipe on 00-project-setup (second commit only edits app.js) -> STILL caught via root-commit diff
            (root / "app.js").write_text("console.log('linted');\n", encoding="utf-8")
            git(root, "add", "app.js")
            git(root, "commit", "-m", "chore: lint fix after wipe")
            p_multi = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer"
            )
            self.assertEqual(p_multi.returncode, 1)
            self.assertTrue(
                any("Contract anti-wipe gate" in e for e in json.loads(p_multi.stdout)["errors"]),
                p_multi.stdout,
            )

            # 8. Restoring protected files makes post-build green again
            git(root, "checkout", seed_sha, "--", "AGENTS.md", "context/feature-specs/01-auth.md", "design/01-auth.md", "docs/prd.md")
            git(root, "add", "-A")
            git(root, "commit", "-m", "fix: restore protected SELCy files")
            p_restored = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer"
            )
            self.assertEqual(p_restored.returncode, 0, p_restored.stdout)

            # 9. Multi-commit wipe on a feature branch (feat/01-auth) -> caught via merge-base(main, HEAD)..HEAD
            git(root, "checkout", "-b", "feat/01-auth")
            (root / "docs" / "prd.md").unlink()
            write_tracker(root, completed="- `00-project-setup` — done\n- `01-auth` — done", next_up="None.")
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): accidental prd delete")
            (root / "auth.js").write_text("export const ok = true;\n", encoding="utf-8")
            git(root, "add", "auth.js")
            git(root, "commit", "-m", "feat(01): follow-up commit")
            git(root, "tag", "feat-01")
            p_br_wipe = run_py(
                VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01", "--review-scope", "defer"
            )
            self.assertEqual(p_br_wipe.returncode, 1)
            errs_br = json.loads(p_br_wipe.stdout)["errors"]
            self.assertTrue(
                any("Contract anti-wipe gate" in e and "docs/prd.md" in e for e in errs_br),
                errs_br,
            )

    def test_v244_models_gate_reviewer_mismatch_blast_radius_and_committed_context(self) -> None:
        """v2.4.4 gates: reject placeholder/same ## Models, catch Reviewer-Model mismatch, warn on blast radius and committed context/ edits."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=1)
            (root / "context" / "security-standards.md").write_text("# Security\n\nRule 1.\n", encoding="utf-8")
            (root / "context" / "architecture-context.md").write_text("# Arch\n\nRule 1.\n", encoding="utf-8")
            (root / "context" / "feature-specs" / "01-auth.md").write_text(
                "# 01 Auth\n\n## Goal\n\nLogin.\n\n## Touches\n\n"
                "- `src/auth/`\n- `app/login/`\n- `lib/session/`\n- `tests/auth/`\n\n"
                "## Blast Radius\n\n### BR-1\n\nUpdates `context/security-standards.md`.\n\n"
                "## Check When Done\n\n- `npm test`\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                models="build: selcy-builder subagent (host-assigned model)\nreview: omniroute/claude-code-v4.1-flash\n",
                extra_manifest="_`context/security-standards.md` — exists — `/selcy-sdd`_\n_`context/architecture-context.md` — exists — `/selcy-sdd`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: seed v244")

            # 1. Placeholder build: fails pre-build
            p_ph = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p_ph.returncode, 1)
            self.assertTrue(any("Models gate" in e and "build:" in e for e in json.loads(p_ph.stdout)["errors"]), p_ph.stdout)

            # 2. Same build:/review: fails pre-build
            write_tracker(
                root,
                models="build: omniroute/claude-code-v4.1-flash\nreview: omniroute/claude-code-v4.1-flash\n",
                extra_manifest="_`context/security-standards.md` — exists — `/selcy-sdd`_\n_`context/architecture-context.md` — exists — `/selcy-sdd`_",
            )
            p_same = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p_same.returncode, 1)
            self.assertTrue(any("same model" in e.lower() for e in json.loads(p_same.stdout)["errors"]), p_same.stdout)

            # 3. Valid distinct models (including hyphenated ID containing 'auto') pass pre-build with blast-radius WARN
            write_tracker(
                root,
                models="build: omniroute/claude-auto-v2\nreview: omniroute/claude-g5.3-flash\n",
                extra_manifest="_`context/security-standards.md` — exists — `/selcy-sdd`_\n_`context/architecture-context.md` — exists — `/selcy-sdd`_",
            )
            p_ok = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)
            warns = json.loads(p_ok.stdout)["warnings"]
            self.assertTrue(any("Blast-radius check" in w and "4 top-level" in w for w in warns), warns)

            # 4. post-build catches Reviewer-Model mismatch against pinned review:
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: pin models")
            git(root, "checkout", "-b", "feat/01-auth")
            (root / "context" / ".reviews").mkdir(parents=True)
            rev = root / "context" / ".reviews" / "01-auth.md"
            rev.write_text(
                "Reviewer-Model: omniroute/stale-wrong-model\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n",
                encoding="utf-8",
            )
            (root / "context" / "security-standards.md").write_text("# Security\n\nRule 1 + BR-1.\n", encoding="utf-8")
            (root / "context" / "architecture-context.md").write_text("# Arch\n\nUnauthorized edit.\n", encoding="utf-8")
            write_tracker(
                root,
                completed="- `01-auth` — done",
                models="build: omniroute/claude-auto-v2\nreview: omniroute/claude-g5.3-flash\n",
                extra_manifest="_`context/security-standards.md` — exists — `/selcy-sdd`_\n_`context/architecture-context.md` — exists — `/selcy-sdd`_\n_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): auth with edits")
            git(root, "tag", "feat-01")

            p_mm = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_mm.returncode, 1)
            d_mm = json.loads(p_mm.stdout)
            self.assertTrue(any("Review provenance mismatch" in e for e in d_mm["errors"]), d_mm["errors"])
            # Authorized security-standards.md (in Blast Radius) must NOT warn; unauthorized architecture-context.md MUST warn
            ctx_warns = [w for w in d_mm["warnings"] if "Committed context/ contract change" in w]
            self.assertTrue(ctx_warns, d_mm["warnings"])
            self.assertIn("architecture-context.md", ctx_warns[0])
            self.assertNotIn("security-standards.md", ctx_warns[0])

            # Fix Reviewer-Model stamp to match pinned review: -> exit 0
            rev.write_text(
                "Reviewer-Model: omniroute/claude-g5.3-flash\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "docs(01): fix reviewer model stamp")
            p_pass = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p_pass.returncode, 0, p_pass.stdout)

    def test_v250_branch_slug_lint_global_stale_and_dod_hint(self) -> None:
        """v2.5.0 gates: branch-slug lint WARN, unresolved global stale WARN (synced clears, feature NN still FAILs), and DoD prose migration hint."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=0)
            (root / "context" / "testing-standards.md").write_text(
                "# Testing\n\n## Definition of Done\n\nAll tests pass and code is reviewed.\n",
                encoding="utf-8",
            )
            (root / "context" / "feature-specs" / "01-change-single-company.md").write_text(
                "# 01 Change Single Company\n\n## Goal\n\nSimplify org model.\n\n"
                "## Commit and Push\n\nCommit on `feat/01-single-company` and tag `feat-01`.\n\n"
                "## Check When Done\n\n- `npm test`\n",
                encoding="utf-8",
            )
            # Remove default 01-auth.md created by write_min_project so 01 resolves unambiguously
            default_spec = root / "context" / "feature-specs" / "01-auth.md"
            if default_spec.exists():
                default_spec.unlink()
            write_tracker(
                root,
                session_notes=(
                    "_stale: security-standards.md — void rule updated — /selcy-sync to recheck specs_\n"
                    "_stale: 02-billing.md — tax rounding changed_"
                ),
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: seed v250")

            # 1. Branch-slug mismatch + global unresolved stale WARN; 02-billing stale must NOT warn for 01
            p1 = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p1.returncode, 0, p1.stdout)
            warns1 = json.loads(p1.stdout)["warnings"]
            self.assertTrue(any("Branch-slug check" in w and "feat/01-single-company" in w and "feat/01-change-single-company" in w for w in warns1), warns1)
            self.assertTrue(any("Global stale marker" in w and "security-standards.md" in w for w in warns1), warns1)
            self.assertFalse(any("02-billing.md" in w for w in warns1), warns1)

            # 2. Marking global stale [synced YYYY-MM-DD] and aligning branch slug clears both warnings
            (root / "context" / "feature-specs" / "01-change-single-company.md").write_text(
                "# 01 Change Single Company\n\n## Goal\n\nSimplify org model.\n\n"
                "## Commit and Push\n\nCommit on `feat/01-change-single-company` and tag `feat-01`.\n\n"
                "## Check When Done\n\n- `npm test`\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                session_notes="_stale: security-standards.md — void rule updated — /selcy-sync to recheck specs [synced 2026-12-22]_",
            )
            p2 = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p2.returncode, 0, p2.stdout)
            warns2 = json.loads(p2.stdout)["warnings"]
            self.assertFalse(any("Branch-slug check" in w for w in warns2), warns2)
            self.assertFalse(any("Global stale marker" in w for w in warns2), warns2)

            # 3. Feature-specific stale marker still hard-FAILs pre-build
            write_tracker(
                root,
                session_notes="_stale: 01-change-single-company.md — regenerated required_",
            )
            p3 = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p3.returncode, 1, p3.stdout)
            self.assertTrue(any("marked stale" in e for e in json.loads(p3.stdout)["errors"]), p3.stdout)

            # 4. Legacy prose DoD warning carries '- [ ]' migration hint
            write_tracker(root, completed="- `01-change-single-company` — done")
            (root / "context" / ".reviews").mkdir(parents=True)
            (root / "context" / ".reviews" / "01-change-single-company.md").write_text(
                "Reviewer-Model: gemini-pro\n\n## Findings\n\nNone.\n",
                encoding="utf-8",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): single company")
            git(root, "tag", "feat-01")
            p4 = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "01")
            self.assertEqual(p4.returncode, 0, p4.stdout)
            warns4 = json.loads(p4.stdout)["warnings"]
            self.assertTrue(any("DoD gate skipped" in w and "migrate prose criteria" in w for w in warns4), warns4)


class TestWavePlan(unittest.TestCase):
    def test_parallel_disjoint_issues_overlap_serialization_and_pending_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            specs = root / "context" / "feature-specs"
            specs.mkdir(parents=True)
            (specs / "00-setup.md").write_text(
                "# 00 Setup\n\n## Depends-On\nnone\n\n## Touches\n- `package.json`\n- `src/db/`\n",
                encoding="utf-8",
            )
            (specs / "04a-summary-csv.md").write_text(
                "# 04a Summary CSV\n\n## Context Needed\n- `context/security-standards.md`\n\n"
                "## Depends-On\n00\n\n## Touches\n- `src/summary/`\n- `src/expenses/csv.js`\n",
                encoding="utf-8",
            )
            (specs / "04b-overdue.md").write_text(
                "# 04b Overdue\n\n## Context Needed\n- `context/data-model.md`\n\n"
                "## Depends-On\n00\n\n## Touches\n- `src/reminders/`\n- `migrations/004_overdue.sql`\n",
                encoding="utf-8",
            )
            (specs / "04c-ui.md").write_text(
                "# 04c UI\n\n## Context Needed\n- `context/ui-context.md`\n\n"
                "## Design Reference\n- Dashboard overview (1360px, 390px)\n\n"
                "## Depends-On\n00\n\n## Touches\n- `public/`\n",
                encoding="utf-8",
            )
            (specs / "04d-summary-overlap.md").write_text(
                "# 04d Overlap\n\n## Depends-On\n00\n\n## Touches\n- `src/summary/extra.js`\n",
                encoding="utf-8",
            )
            write_tracker(root, completed="- `00-setup` — done")

            p = run_py(WAVE_PLAN_PY, td, "--pending-only", "--concurrency", "4", "--milestone", "m1-kasdesk")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            doc = json.loads(p.stdout)
            self.assertTrue(doc["ok"])
            self.assertEqual(doc["scheduled_issues"], 4)
            # Wave 1 must pack 04a, 04b, 04c in parallel while serializing 04d due to src/summary/ overlap!
            w1_ids = [x["id"] for x in doc["waves"][0]["issues"]]
            w2_ids = [x["id"] for x in doc["waves"][1]["issues"]]
            self.assertEqual(w1_ids, ["04a", "04b", "04c"])
            self.assertEqual(w2_ids, ["04d"])
            self.assertTrue(doc["waves"][0]["parallel"])
            self.assertEqual(len(doc["serialized_overlaps"]), 1)
            self.assertEqual(doc["waves"][0]["issues"][0]["context_needed"], ["context/security-standards.md"])
            needs_map = {x["id"]: x["needs_design"] for x in doc["waves"][0]["issues"]}
            self.assertEqual(needs_map, {"04a": False, "04b": False, "04c": True})

    def test_cycle_detection_exits_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            specs = root / "context" / "feature-specs"
            specs.mkdir(parents=True)
            (specs / "01-a.md").write_text("# 01 A\n\n## Depends-On\n02\n", encoding="utf-8")
            (specs / "02-b.md").write_text("# 02 B\n\n## Depends-On\n01\n", encoding="utf-8")
            p = run_py(WAVE_PLAN_PY, td)
            self.assertEqual(p.returncode, 1)
            doc = json.loads(p.stdout)
            self.assertFalse(doc["ok"])
            self.assertEqual(doc["cycle_candidates"], ["01", "02"])


class TestBenchmarkCollect(unittest.TestCase):
    def test_parses_completed_ignoring_dates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=2)
            (root / "context" / ".reviews").mkdir(parents=True)
            (root / "context" / ".reviews" / "01-auth.md").write_text(
                "## Findings\n\n[Spec] should fix src/a.ts:10 — missing check\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [x] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                completed="- `01-auth` — done (2026-12-06)\n- 2026-12-07 — note about 99 items",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): auth")
            git(root, "tag", "feat-01")

            p = run_py(BENCHMARK_PY, td, "--arm", "selcy")
            self.assertEqual(p.returncode, 0, p.stderr)
            doc = json.loads(p.stdout)
            self.assertEqual(doc["completed_features"], ["01"])
            self.assertEqual((doc["gate_pass"], doc["gate_total"]), (1, 1))
            self.assertEqual(doc["findings_by_severity"]["should fix"], 1)
            self.assertEqual((doc["dod_answered"], doc["dod_unanswered"]), (2, 0))

    def test_ranked_review_summary_ignores_headings_and_negations(self) -> None:
        """v2.1.2 parser: headings and negation prose never inflate blocks-close / should-fix counts."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, dod_items=1)
            (root / "context" / ".reviews").mkdir(parents=True)
            (root / "context" / ".reviews" / "milestone-m2.md").write_text(
                "Reviewer-Model: gemini-pro\n\n"
                "## Lens: Standards\n\n**[standards] nit** `src/a.js:10` — minor dup.\n\n"
                "## Ranked findings\n\n"
                "### blocks close\n\nNone. No finding in this review reaches blocks-close severity.\n\n"
                "### should fix\n\nNone carried forward.\n\n"
                "### nit\n\n"
                "1. **[standards] `src/a.js:10`** — minor dup.\n"
                "2. **[tests] `test/a.test.js:5`** — tighten assertion.\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n",
                encoding="utf-8",
            )
            write_tracker(
                root,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat(01): clean ranked review")
            git(root, "tag", "feat-01")

            p = run_py(BENCHMARK_PY, td, "--arm", "selcy")
            self.assertEqual(p.returncode, 0, p.stderr)
            doc = json.loads(p.stdout)
            self.assertEqual(doc["findings_by_severity"], {"blocks close": 0, "should fix": 0, "nit": 2})

            import importlib.util
            spec_mg = importlib.util.spec_from_file_location("mg_mod_test", MILESTONE_GIT_PY)
            mg_mod = importlib.util.module_from_spec(spec_mg)
            spec_mg.loader.exec_module(mg_mod)
            findings_s, dod_s = mg_mod.read_review_summary(root, "01", milestone="m2")
            self.assertEqual(findings_s, "milestone: B:0 S:0 N:2")
            self.assertEqual(dod_s, "1/1")


class TestMilestoneGit(unittest.TestCase):
    def test_milestone_lifecycle_gate_conflict_and_finish(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base_dir = pathlib.Path(td)
            repo = base_dir / "app"
            repo.mkdir()
            write_min_project(repo, dod_items=2)
            (repo / "src").mkdir()
            (repo / "src" / "shared.txt").write_text("base\n", encoding="utf-8")
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "chore: initial app")

            # 1. Start milestone integration branch
            p_start = run_py(MILESTONE_GIT_PY, "start", "--project-dir", str(repo), "--milestone", "m1-auth")
            self.assertEqual(p_start.returncode, 0, p_start.stdout + p_start.stderr)
            d_start = json.loads(p_start.stdout)
            self.assertEqual(d_start["branch"], "milestone/m1-auth")
            self.assertTrue(d_start["created"])

            # 2. Spawn isolated feature worktree off milestone
            wt1 = base_dir / "wt-01"
            p_wt = run_py(
                MILESTONE_GIT_PY, "feature-worktree",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--feature", "01", "--slug", "login", "--worktree-dir", str(wt1),
            )
            self.assertEqual(p_wt.returncode, 0, p_wt.stdout + p_wt.stderr)
            self.assertTrue(wt1.is_dir())

            # 3. Merge MUST be refused if verify-gate fails (not yet Completed / no review DoD)
            (wt1 / "src" / "auth.txt").write_text("login v1\n", encoding="utf-8")
            git(wt1, "add", "-A")
            git(wt1, "commit", "-m", "feat(01): partial")
            p_blocked = run_py(
                MILESTONE_GIT_PY, "merge-feature",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--feature", "01", "--branch", "feat/01-login", "--worktree", str(wt1),
            )
            self.assertEqual(p_blocked.returncode, 1)
            self.assertTrue(json.loads(p_blocked.stdout)["gate_failed"])

            # 4. Satisfy tracker + DoD review + feat-01 tag inside worktree, then merge succeeds
            (wt1 / "context" / ".reviews").mkdir(parents=True, exist_ok=True)
            (wt1 / "context" / ".reviews" / "01-auth.md").write_text(
                "## Findings\n\n[Spec] no findings\n\n## Definition of Done\n\n"
                "- [x] Standing item 1\n- [x] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                wt1,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(wt1, "add", "-A")
            git(wt1, "commit", "-m", "feat(01): complete auth with DoD")
            git(wt1, "tag", "feat-01")

            p_merge = run_py(
                MILESTONE_GIT_PY, "merge-feature",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--feature", "01", "--branch", "feat/01-login", "--worktree", str(wt1),
            )
            self.assertEqual(p_merge.returncode, 0, p_merge.stdout + p_merge.stderr)
            d_merge = json.loads(p_merge.stdout)
            self.assertTrue(d_merge["ok"])
            self.assertTrue(d_merge["worktree_removed"])
            self.assertFalse(wt1.exists())

            # 5. Merge conflict must abort cleanly and return conflict=True
            wt2 = base_dir / "wt-02"
            run_py(
                MILESTONE_GIT_PY, "feature-worktree",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--feature", "02", "--slug", "clash", "--worktree-dir", str(wt2),
            )
            # Diverging edits to src/shared.txt on milestone vs feat/02-clash
            (repo / "src" / "shared.txt").write_text("milestone change\n", encoding="utf-8")
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "chore: milestone edit")

            (wt2 / "src" / "shared.txt").write_text("feature 02 conflicting change\n", encoding="utf-8")
            git(wt2, "add", "-A")
            git(wt2, "commit", "-m", "feat(02): conflicting edit")

            p_conf = run_py(
                MILESTONE_GIT_PY, "merge-feature",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--feature", "02", "--branch", "feat/02-clash", "--worktree", str(wt2), "--skip-gate",
            )
            self.assertEqual(p_conf.returncode, 1)
            d_conf = json.loads(p_conf.stdout)
            self.assertTrue(d_conf["conflict"])
            self.assertIn("src/shared.txt", d_conf["conflicting_files"])
            # Tree must be clean after clean abort!
            self.assertEqual(git(repo, "status", "--porcelain").stdout.strip(), "")
            git(repo, "worktree", "remove", "--force", str(wt2))

            # 6. Finish milestone (local-only): verifies feature 01, writes PR body, creates milestone tag, never merges main
            body_out = base_dir / "pr-body.md"
            p_fin = run_py(
                MILESTONE_GIT_PY, "finish",
                "--project-dir", str(repo), "--milestone", "m1-auth",
                "--features", "01", "--base", "main", "--tag", "--body-file", str(body_out),
            )
            self.assertEqual(p_fin.returncode, 0, p_fin.stdout + p_fin.stderr)
            d_fin = json.loads(p_fin.stdout)
            self.assertTrue(d_fin["ok"])
            self.assertTrue(d_fin["local_only"])
            self.assertEqual(d_fin["tag"], "milestone-m1-auth")
            self.assertTrue(body_out.is_file())
            pr_md = body_out.read_text(encoding="utf-8")
            self.assertIn("`01-auth`", pr_md)
            self.assertIn("2/2", pr_md)
            self.assertIn("Human Review Checklist", pr_md)
            # Confirm main was NOT modified!
            main_sha = git(repo, "rev-parse", "main").stdout.strip()
            mile_sha = git(repo, "rev-parse", "milestone/m1-auth").stdout.strip()
            self.assertNotEqual(main_sha, mile_sha)

    def test_parallel_worktree_tracker_auto_reconcile(self) -> None:
        """Parallel wave worktrees editing context/progress-tracker.md simultaneously auto-reconcile cleanly."""
        with tempfile.TemporaryDirectory() as td:
            base_dir = pathlib.Path(td)
            repo = base_dir / "app"
            repo.mkdir()
            write_min_project(repo, dod_items=2)
            (repo / "context" / "feature-specs" / "02a-comments.md").write_text("# 02a\n\n## Goal\nComments\n", encoding="utf-8")
            (repo / "context" / "feature-specs" / "02b-alerts.md").write_text("# 02b\n\n## Goal\nAlerts\n", encoding="utf-8")
            write_tracker(
                repo,
                next_up="1. `02a-comments` — comments\n2. `02b-alerts` — alerts",
                completed="- `01-auth` — done",
            )
            (repo / "src").mkdir()
            (repo / "src" / "base.txt").write_text("base\n", encoding="utf-8")
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "chore: wave 2 base")

            run_py(MILESTONE_GIT_PY, "start", "--project-dir", str(repo), "--milestone", "m2-par")
            wt_a = base_dir / "wt-02a"
            wt_b = base_dir / "wt-02b"
            run_py(MILESTONE_GIT_PY, "feature-worktree", "--project-dir", str(repo), "--milestone", "m2-par",
                   "--feature", "02a", "--slug", "comments", "--worktree-dir", str(wt_a))
            run_py(MILESTONE_GIT_PY, "feature-worktree", "--project-dir", str(repo), "--milestone", "m2-par",
                   "--feature", "02b", "--slug", "alerts", "--worktree-dir", str(wt_b))

            # Both worktrees edit disjoint code files AND adjacent lines of progress-tracker.md
            (wt_a / "src" / "comments.txt").write_text("comments\n", encoding="utf-8")
            write_tracker(wt_a, next_up="1. `02b-alerts` — alerts", completed="- `01-auth` — done\n- `02a-comments` — done")
            git(wt_a, "add", "-A")
            git(wt_a, "commit", "-m", "feat(02a): comments")
            git(wt_a, "tag", "feat-02a")

            (wt_b / "src" / "alerts.txt").write_text("alerts\n", encoding="utf-8")
            write_tracker(wt_b, next_up="1. `02a-comments` — comments", completed="- `01-auth` — done\n- `02b-alerts` — done")
            git(wt_b, "add", "-A")
            git(wt_b, "commit", "-m", "feat(02b): alerts")
            git(wt_b, "tag", "feat-02b")

            m1 = run_py(MILESTONE_GIT_PY, "merge-feature", "--project-dir", str(repo), "--milestone", "m2-par",
                        "--feature", "02a", "--branch", "feat/02a-comments", "--worktree", str(wt_a), "--defer-review")
            self.assertEqual(m1.returncode, 0, m1.stdout + m1.stderr)

            m2 = run_py(MILESTONE_GIT_PY, "merge-feature", "--project-dir", str(repo), "--milestone", "m2-par",
                        "--feature", "02b", "--branch", "feat/02b-alerts", "--worktree", str(wt_b), "--defer-review")
            self.assertEqual(m2.returncode, 0, m2.stdout + m2.stderr)
            d2 = json.loads(m2.stdout)
            self.assertTrue(d2["ok"])
            self.assertTrue(d2["tracker_auto_reconciled"])

            merged_tracker = (repo / "context" / "progress-tracker.md").read_text(encoding="utf-8")
            self.assertIn("`02a-comments`", merged_tracker)
            self.assertIn("`02b-alerts`", merged_tracker)
            self.assertNotIn("<<<<<<<", merged_tracker)
            # Post-build gate must pass cleanly for both 02a and 02b on the merged milestone branch!
            for fid in ("02a", "02b"):
                pg = run_py(VERIFY_GATE_PY, str(repo), "--mode", "post-build", "--feature", fid, "--review-scope", "defer")
                self.assertEqual(pg.returncode, 0, pg.stdout + pg.stderr)

    def test_milestone_deferred_review_enforced_at_finish(self) -> None:
        """M8 optimization: fast 0-token per-feature merges with DoD strictly enforced at milestone finish."""
        with tempfile.TemporaryDirectory() as td:
            base_dir = pathlib.Path(td)
            repo = base_dir / "app"
            repo.mkdir()
            write_min_project(repo, dod_items=2)
            (repo / "src").mkdir()
            (repo / "src" / "app.txt").write_text("base\n", encoding="utf-8")
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "chore: initial app")

            p_start = run_py(MILESTONE_GIT_PY, "start", "--project-dir", str(repo), "--milestone", "m1-kasdesk")
            self.assertEqual(p_start.returncode, 0, p_start.stdout + p_start.stderr)

            wt1 = base_dir / "wt-01"
            p_wt = run_py(
                MILESTONE_GIT_PY, "feature-worktree",
                "--project-dir", str(repo), "--milestone", "m1-kasdesk",
                "--feature", "01", "--slug", "auth", "--worktree-dir", str(wt1),
            )
            self.assertEqual(p_wt.returncode, 0, p_wt.stdout + p_wt.stderr)

            # Complete feature 01 WITHOUT any per-feature review file
            (wt1 / "src" / "auth.txt").write_text("auth ok\n", encoding="utf-8")
            write_tracker(wt1, completed="- `01-auth` — done")
            git(wt1, "add", "-A")
            git(wt1, "commit", "-m", "feat(01): auth")
            git(wt1, "tag", "feat-01")

            # merge-feature WITH --defer-review succeeds (0-token mechanical gates still pass)
            p_mg = run_py(
                MILESTONE_GIT_PY, "merge-feature",
                "--project-dir", str(repo), "--milestone", "m1-kasdesk",
                "--feature", "01", "--branch", "feat/01-auth", "--worktree", str(wt1),
                "--defer-review",
            )
            self.assertEqual(p_mg.returncode, 0, p_mg.stdout + p_mg.stderr)
            self.assertTrue(json.loads(p_mg.stdout)["ok"])

            # finish MUST FAIL while milestone review file is missing
            p_fin_miss = run_py(
                MILESTONE_GIT_PY, "finish",
                "--project-dir", str(repo), "--milestone", "m1-kasdesk",
                "--features", "01", "--base", "main", "--tag",
            )
            self.assertEqual(p_fin_miss.returncode, 1)
            d_miss = json.loads(p_fin_miss.stdout)
            self.assertTrue(d_miss["gate_failed"])

            # finish MUST STILL FAIL if milestone review leaves any DoD item open
            (repo / "context" / ".reviews").mkdir(parents=True, exist_ok=True)
            (repo / "context" / ".reviews" / "milestone-m1-kasdesk.md").write_text(
                "## Findings\n\n[Security] should-fix src/auth.txt:1 — harden cookie\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [ ] Standing item 2\n",
                encoding="utf-8",
            )
            write_tracker(
                repo,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "docs(review): partial milestone DoD")
            p_fin_open = run_py(
                MILESTONE_GIT_PY, "finish",
                "--project-dir", str(repo), "--milestone", "m1-kasdesk",
                "--features", "01", "--base", "main", "--tag",
            )
            self.assertEqual(p_fin_open.returncode, 1)
            self.assertTrue(json.loads(p_fin_open.stdout)["gate_failed"])

            # Answer all DoD items in milestone-m1-kasdesk.md -> finish AND benchmark_collect succeed
            (repo / "context" / ".reviews" / "milestone-m1-kasdesk.md").write_text(
                "## Findings\n\n[Security] should-fix src/auth.txt:1 — harden cookie\n\n"
                "## Definition of Done\n\n- [x] Standing item 1\n- [n/a: covered] Standing item 2\n",
                encoding="utf-8",
            )
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "docs(review): complete milestone DoD")

            body_out = base_dir / "pr-m8.md"
            p_fin_ok = run_py(
                MILESTONE_GIT_PY, "finish",
                "--project-dir", str(repo), "--milestone", "m1-kasdesk",
                "--features", "01", "--base", "main", "--tag", "--body-file", str(body_out),
            )
            self.assertEqual(p_fin_ok.returncode, 0, p_fin_ok.stdout + p_fin_ok.stderr)
            pr_md = body_out.read_text(encoding="utf-8")
            self.assertIn("milestone: B:0 S:1 N:0", pr_md)
            self.assertIn("2/2", pr_md)

            p_bc = run_py(BENCHMARK_PY, str(repo), "--arm", "selcy")
            self.assertEqual(p_bc.returncode, 0, p_bc.stdout + p_bc.stderr)
            bc_doc = json.loads(p_bc.stdout)
            self.assertEqual((bc_doc["gate_pass"], bc_doc["gate_total"]), (1, 1))
            self.assertEqual(bc_doc["findings_by_severity"]["should fix"], 1)
            self.assertEqual((bc_doc["dod_answered"], bc_doc["dod_unanswered"]), (2, 0))

    def test_finish_reports_missing_feature_tags(self) -> None:
        """v2.4.4: milestone-git finish reports missing feat-<NN> tags without failing legacy repos."""
        with tempfile.TemporaryDirectory() as td:
            base_dir = pathlib.Path(td)
            repo = base_dir / "app"
            repo.mkdir()
            write_min_project(repo, dod_items=1)
            (repo / "src").mkdir()
            (repo / "src" / "a.txt").write_text("base\n", encoding="utf-8")
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "chore: seed")

            run_py(MILESTONE_GIT_PY, "start", "--project-dir", str(repo), "--milestone", "m-tag")
            (repo / "context" / ".reviews").mkdir(parents=True, exist_ok=True)
            (repo / "context" / ".reviews" / "milestone-m-tag.md").write_text(
                "Reviewer-Model: gemini-pro\n\n## Definition of Done\n\n- [x] Standing item 1\n",
                encoding="utf-8",
            )
            write_tracker(
                repo,
                completed="- `01-auth` — done",
                extra_manifest="_`context/.reviews/` — exists — `/selcy-check review`_",
            )
            git(repo, "add", "-A")
            git(repo, "commit", "-m", "feat(01): done without tag")

            p = run_py(
                MILESTONE_GIT_PY, "finish",
                "--project-dir", str(repo), "--milestone", "m-tag", "--features", "01", "--base", "main",
            )
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            doc = json.loads(p.stdout)
            self.assertEqual(doc["missing_feature_tags"], ["01"])
            self.assertTrue(any("feat-01" in w for w in doc["warnings"]), doc["warnings"])


class TestSecurityScan(unittest.TestCase):
    def test_clean_repo_passes_and_ignores_example_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            init_git_repo(root)
            (root / ".gitignore").write_text(".env\n.env.*\n!.env.example\n", encoding="utf-8")
            (root / ".env.example").write_text("DATABASE_URL=postgres://user:examplepass123@localhost/db\n", encoding="utf-8")
            (root / "app.py").write_text("import os\nKEY = os.environ.get('API_KEY')\n", encoding="utf-8")
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: clean repo")

            p = run_py(SECURITY_SCAN_PY, td, "--skip-dep-audit", "--builtin-only")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            doc = json.loads(p.stdout)
            self.assertTrue(doc["ok"])
            self.assertEqual(doc["secrets"], [])
            self.assertEqual(doc["tracked_env_files"], [])

    def test_catches_secrets_tracked_env_redacts_and_writes_check_md(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            init_git_repo(root)
            # Construct synthetic secrets dynamically so this test file itself stays clean
            fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
            fake_jwt = "super_real_prod_signing_secret_987654"
            (root / "config.py").write_text(
                f'AWS = "{fake_aws}"\n'
                f'jwt_secret = "{fake_jwt}"\n'
                f'ignored = "{fake_aws}"  # selcy-ignore-secret\n',
                encoding="utf-8",
            )
            (root / ".env").write_text("PORT=3000\n", encoding="utf-8")
            git(root, "add", "-A")
            git(root, "commit", "-m", "feat: oops")

            p = run_py(
                SECURITY_SCAN_PY, td, "--skip-dep-audit", "--builtin-only",
                "--write-check-md", "docs/CHECK.md",
            )
            self.assertEqual(p.returncode, 1)
            # Raw secret values MUST NEVER appear in stdout or CHECK.md
            self.assertNotIn(fake_aws, p.stdout)
            self.assertNotIn(fake_jwt, p.stdout)
            doc = json.loads(p.stdout)
            self.assertFalse(doc["ok"])
            self.assertEqual(len(doc["secrets"]), 2)
            self.assertEqual(doc["tracked_env_files"], [".env"])
            check_text = (root / "docs" / "CHECK.md").read_text(encoding="utf-8")
            self.assertIn("## Security Scan Evidence", check_text)
            self.assertIn("<REDACTED>", check_text)
            self.assertNotIn(fake_aws, check_text)
            self.assertNotIn(fake_jwt, check_text)

    def test_warns_tracked_non_dot_env_file(self) -> None:
        """v2.4.4: tracked *.env files (like tests/test.env) emit a warning even when not named '.env'."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            init_git_repo(root)
            (root / ".gitignore").write_text(".env\n.env.*\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test.env").write_text("PORT=3001\n", encoding="utf-8")
            git(root, "add", "-A")
            git(root, "commit", "-m", "chore: test env")

            p = run_py(SECURITY_SCAN_PY, td, "--skip-dep-audit", "--builtin-only")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            doc = json.loads(p.stdout)
            self.assertEqual(doc["tracked_env_files"], [])
            self.assertTrue(any("tests/test.env" in w for w in doc["warnings"]), doc["warnings"])


class TestGenerateCI(unittest.TestCase):
    def test_generates_node_ci_bundles_runnable_gates_and_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, with_git=True)
            (root / ".gitignore").write_text(".env\n", encoding="utf-8")
            (root / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
            (root / "package.json").write_text(
                json.dumps({"name": "demo", "scripts": {"lint": "eslint .", "typecheck": "tsc --noEmit", "test": "vitest run"}}),
                encoding="utf-8",
            )

            # Dry run does not write files
            p_dry = run_py(GENERATE_CI_PY, td, "--dry-run", "--codeowners", "alice")
            self.assertEqual(p_dry.returncode, 0, p_dry.stdout + p_dry.stderr)
            d_dry = json.loads(p_dry.stdout)
            self.assertEqual((d_dry["stack"], d_dry["package_manager"]), ("node", "pnpm"))
            self.assertEqual(d_dry["detected_steps"], ["Lint", "Typecheck", "Tests"])
            self.assertFalse((root / ".github" / "workflows" / "ci.yml").exists())

            # Real run writes workflow, CODEOWNERS, and standalone scripts/selcy/*
            p_run = run_py(GENERATE_CI_PY, td, "--codeowners", "alice")
            self.assertEqual(p_run.returncode, 0, p_run.stdout + p_run.stderr)
            ci_yml = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
            self.assertIn("pnpm run lint", ci_yml)
            self.assertIn("pnpm run typecheck", ci_yml)
            self.assertIn("pnpm run test", ci_yml)
            self.assertNotIn("pnpm run build", ci_yml)
            self.assertIn("milestone/*", ci_yml)
            self.assertIn("scripts/selcy/verify-gate.py", ci_yml)
            self.assertIn("scripts/selcy/security-scan.py", ci_yml)
            self.assertIn("/context/ @alice", (root / ".github" / "CODEOWNERS").read_text(encoding="utf-8"))

            # Verify copied scripts run standalone inside the target repo!
            p_vg = run_py(root / "scripts" / "selcy" / "verify-gate.py", td, "--mode", "bootstrap", cwd=root)
            self.assertEqual(p_vg.returncode, 0, p_vg.stdout + p_vg.stderr)
            p_ss = run_py(root / "scripts" / "selcy" / "security-scan.py", td, "--skip-dep-audit", "--builtin-only", cwd=root)
            self.assertEqual(p_ss.returncode, 0, p_ss.stdout + p_ss.stderr)

            # Second run without --force refuses overwrite
            p_dup = run_py(GENERATE_CI_PY, td, "--codeowners", "alice")
            self.assertEqual(p_dup.returncode, 1)
            self.assertTrue(json.loads(p_dup.stdout)["exists"])

            # With --force succeeds
            p_force = run_py(GENERATE_CI_PY, td, "--codeowners", "alice", "--force")
            self.assertEqual(p_force.returncode, 0, p_force.stdout)


class TestDesignScripts(unittest.TestCase):
    def test_link_design_artifact_external_in_place_guard_and_screenshot_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            od_dir = base / "od-proj"
            od_dir.mkdir()
            ext_html = od_dir / "01-dash.html"
            ext_html.write_text("<!doctype html><html><body><h1>Dash</h1></body></html>", encoding="utf-8")

            proj = base / "app"
            proj.mkdir()

            # 1. Link external Open Design artifact cleanly
            p1 = run_py(
                LINK_DESIGN_PY,
                "--project-dir", str(proj),
                "--resolved-dir", str(od_dir),
                "--artifact", "01-dash.html",
                "--link-name", "01-dash-ref.html",
            )
            self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
            d1 = json.loads(p1.stdout)
            self.assertIn(d1["mode"], ("relative_symlink", "copied_fallback", "absolute_symlink_cross_drive"))
            self.assertTrue((proj / "design" / "01-dash-ref.html").is_file())

            # 2. Regression: in-place static-html-fallback file MUST NOT be unlinked when source == link_path
            local_html = proj / "design" / "02-local-ref.html"
            local_body = "<!doctype html><html><body style='background:#f4f1ea;color:#1c1917'><h1>Local</h1></body></html>"
            local_html.write_text(local_body, encoding="utf-8")
            p2 = run_py(
                LINK_DESIGN_PY,
                "--project-dir", str(proj),
                "--resolved-dir", str(proj / "design"),
                "--artifact", "02-local-ref.html",
                "--link-name", "02-local-ref.html",
            )
            self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
            d2 = json.loads(p2.stdout)
            self.assertEqual(d2["mode"], "in_place_existing")
            self.assertTrue(local_html.is_file())
            self.assertEqual(local_html.read_text(encoding="utf-8"), local_body)

            # 3. --screenshot-only requires --screenshot; if Chromium exists on host, renders real PNG
            p_bad = run_py(
                LINK_DESIGN_PY,
                "--project-dir", str(proj),
                "--artifact", "design/02-local-ref.html",
                "--screenshot-only",
            )
            self.assertEqual(p_bad.returncode, 2)

            lda = load_module("selcy_lda", LINK_DESIGN_PY)
            if lda.find_headless_chromium():
                p3 = run_py(
                    LINK_DESIGN_PY,
                    "--project-dir", str(proj),
                    "--artifact", "design/02-local-ref.html",
                    "--screenshot", "design/02-local.png",
                    "--screenshot-only",
                    "--width", "390",
                    "--height", "844",
                )
                self.assertEqual(p3.returncode, 0, p3.stdout + p3.stderr)
                d3 = json.loads(p3.stdout)
                self.assertEqual(d3["mode"], "screenshot_only")
                png_bytes = (proj / "design" / "02-local.png").read_bytes()
                self.assertTrue(png_bytes.startswith(b"\x89PNG"))

    def test_check_design_artifact_catches_anti_slop_and_validates_clean_contract(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "context").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: static-html-fallback\n"
                "Palette: bg `#F7F5F0`, surface `#FFFFFF`, text `#1C1917`, primary `#0F766E`.\n",
                encoding="utf-8",
            )
            # Dirty HTML violating every anti-slop rule + external CDN
            (root / "design" / "01-ledger-ref.html").write_text(
                '<!doctype html><html><head>'
                '<script src="https://cdn.tailwindcss.com"></script>'
                '<style>body{background:#6366f1;}</style></head><body>'
                '<div class="bg-indigo-600"><h1>\U0001F680 Ledger</h1>'
                '<p>Lorem ipsum for John Doe</p>'
                '<button onclick="alert(\'hi\')">Submit</button>'
                '<a href="#">Click here</a></div></body></html>',
                encoding="utf-8",
            )
            (root / "design" / "01-ledger.md").write_text(
                "# Design 01 — Ledger\n\ndesign backend: static-html-fallback\n\n## Frame index\n- desktop\n",
                encoding="utf-8",
            )

            p_fail = run_py(CHECK_DESIGN_PY, td, "--feature", "01")
            self.assertEqual(p_fail.returncode, 1)
            doc_fail = json.loads(p_fail.stdout)
            rules = {v["rule"] for v in doc_fail["violations"]}
            self.assertEqual(
                rules,
                {
                    "anti_slop_demo_js",
                    "anti_slop_emoji_icons",
                    "anti_slop_default_purple",
                    "anti_slop_placeholder_copy",
                    "anti_slop_generic_cta",
                    "fallback_external_cdn",
                    "token_alignment",
                },
            )
            self.assertTrue(any("missing required design note field" in e.lower() for e in doc_fail["errors"]))
            self.assertTrue(any("missing png" in e.lower() for e in doc_fail["errors"]))

            # Clean HTML with ratified tokens, clean typographic glyphs (×, →, ✓), and prose "confirm (" (no false positives)
            (root / "design" / "01-ledger-ref.html").write_text(
                "<!doctype html><html><head><style>"
                ":root{--bg:#F7F5F0;--surface:#FFFFFF;--text:#1C1917;--primary:#0F766E;}"
                "@media (max-width:480px){.grid{display:block;}}"
                "</style></head><body>"
                "<main><h1>Operating Ledger</h1>"
                "<p>Please confirm (within 5 minutes) before closing the period \u2192 \u2713</p>"
                "<button type='button' aria-label='Close'>\u00d7</button>"
                "<button type='button'>Record Expense</button></main></body></html>",
                encoding="utf-8",
            )
            (root / "design" / "01-ledger.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            (root / "design" / "01-ledger.md").write_text(
                "# Design 01 — Ledger\n\n"
                "design backend: static-html-fallback\n"
                "quality bar: built-in + check-design-artifact.py\n\n"
                "## Frame index\n- `01-ledger-ref.html` (1360px, 390px)\n\n"
                "## Tokens used\n- `#F7F5F0`, `#FFFFFF`, `#1C1917`, `#0F766E`\n\n"
                "## Intentional cross-breakpoint differences\n- Stacked summary cards at 390px.\n\n"
                "## Ready-made components\n- None (pure CSS).\n\n"
                "## References used\n- `awesome-design-md` dashboard summary header + dense ledger table.\n\n"
                "## Undrawn states\n- Loading skeleton, empty state, error banner.\n\n"
                "## Artifact locations\n- `design/01-ledger-ref.html`, `design/01-ledger.png`\n",
                encoding="utf-8",
            )

            p_ok = run_py(CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)
            doc_ok = json.loads(p_ok.stdout)
            self.assertTrue(doc_ok["ok"])
            self.assertEqual(doc_ok["violations"], [])
            self.assertEqual(doc_ok["artifacts"][0]["token_coverage"]["matched_count"], 4)

            # DECLINED note passes honestly, but rejects counterfeit gate pass claims
            (root / "design" / "02-api.md").write_text(
                "DECLINED — design skipped, no frame to compare against\n\nDeclined by engineer.\n",
                encoding="utf-8",
            )
            p_dec = run_py(CHECK_DESIGN_PY, td, "--feature", "02")
            self.assertEqual(p_dec.returncode, 0, p_dec.stdout)
            self.assertTrue(json.loads(p_dec.stdout)["declined"])

            (root / "design" / "02-api.md").write_text(
                "DECLINED — design skipped\n\nAnti-Slop Gate: PASS\n",
                encoding="utf-8",
            )
            p_dec_bad = run_py(CHECK_DESIGN_PY, td, "--feature", "02")
            self.assertEqual(p_dec_bad.returncode, 1)

    def test_verify_gate_pre_build_design_checks_empty_and_retired_backend(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            write_min_project(root, design_ref=False)
            (root / "context" / "feature-specs" / "02a-panel.md").write_text(
                "# 02a Panel\n\n## Goal\nUI panel.\n\n## Design Reference\n- Panel (1360px, 390px)\n",
                encoding="utf-8",
            )
            (root / "design").mkdir()
            (root / "design" / "02a-panel.md").write_text(
                "# Design 02a\n\ndesign backend: pen.dev\n", encoding="utf-8"
            )
            (root / "design" / "02a-panel-ref.html").write_text("", encoding="utf-8")
            write_tracker(root, design="_feature 02a designed, artifacts at design/02a-panel.md_")

            p_fail = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "02a")
            self.assertEqual(p_fail.returncode, 1)
            errs = json.loads(p_fail.stdout)["errors"]
            self.assertTrue(any("empty reference artifact" in e.lower() for e in errs), errs)
            self.assertTrue(any("retired design backend" in e.lower() for e in errs), errs)

            (root / "design" / "02a-panel.md").write_text(
                "# Design 02a\n\ndesign backend: static-html-fallback\n", encoding="utf-8"
            )
            (root / "design" / "02a-panel-ref.html").write_text("<html><body>ok</body></html>", encoding="utf-8")
            (root / "design" / "02a-panel.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            p_ok = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "02a")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)
            self.assertEqual(json.loads(p_ok.stdout)["warnings"], [])

    def test_indented_subbullets_under_resolved_blocker_do_not_retrigger_gate(self) -> None:
        """Round 5 regression: indented sub-bullets under a RESOLVED finding must not be parsed as open blockers."""
        vg = load_module("selcy_vg_subbullet", VERIFY_GATE_PY)
        resolved_review = (
            "Reviewer-Model: claude-code-v4.1-flash\n\n"
            "## Ranked findings\n\n"
            "### blocks close\n\n"
            "None. Finding #1 RESOLVED in 3d8154e.\n\n"
            "1. **[Spec · RE-VERIFIED `3d8154e`: RESOLVED] Desktop table 303px short.**\n"
            "   - **Resolution (`3d8154e`):** `public/app.js` emits 7 `<td>`s per row.\n"
            "   - **Re-verification (Chrome):** 10/10 rows aligned.\n"
            "   - **Debug-log hook:** `REVIEW-m1-01` marked resolved.\n\n"
            "### should fix\n\n"
            "2. **[Spec · RESOLVED] Mobile drawer overlap fixed.**\n"
            "   - **Observed:** 17px gap.\n"
            "3. **[Spec] Documented deviation kept open.**\n\n"
            "### nit\n\n"
            "4. **[Standards] Minor comment polish.**\n"
        )
        self.assertEqual(vg.find_unresolved_blockers(resolved_review), [])
        self.assertEqual(
            vg.count_review_findings(resolved_review),
            {"blocks close": 0, "should fix": 1, "nit": 1},
        )

        # Must STILL catch an unresolved finding whose status sits in an indented sub-bullet
        open_review = (
            "### blocks close\n\n"
            "1. **[Spec] Broken column alignment.**\n"
            "   - **Observation:** 8 cells under 7 headers.\n"
            "   - **Status: OPEN — NOT RESOLVED.**\n"
        )
        blockers = vg.find_unresolved_blockers(open_review)
        self.assertEqual(len(blockers), 1)
        self.assertIn("Broken column alignment", blockers[0])

    def test_check_design_artifact_table_columns_favicon_size_and_impeccable_cli(self) -> None:
        """v2.3.0: table column parity, favicon/size warnings, and impeccable-prototype CLI integration."""
        import os

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "context").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: impeccable-prototype\n"
                "Palette: `#F4F2ED`, `#FFFFFF`, `#181A1F`, `#0F6E6E`.\n",
                encoding="utf-8",
            )
            (root / "design" / "01-board.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            (root / "design" / "01-board.md").write_text(
                "# Design 01 — Board\n\n"
                "design backend: impeccable-prototype\n"
                "quality bar: companion (impeccable) + check-design-artifact.py\n\n"
                "## Frame index\n- `01-board-ref.html` (1360px, 390px)\n\n"
                "## Tokens used\n- `#F4F2ED`, `#FFFFFF`, `#181A1F`, `#0F6E6E`\n\n"
                "## Intentional cross-breakpoint differences\n- Card stack at 390px.\n\n"
                "## Ready-made components\n- None.\n\n"
                "## References used\n- `impeccable` Operate mode + craft floor.\n\n"
                "## Undrawn states\n- Loading, empty, error.\n\n"
                "## Artifact locations\n- `design/01-board-ref.html`, `design/01-board.png`\n",
                encoding="utf-8",
            )
            # 1. Table with 3 <th> headers but 4 <td> cells in tbody (Round 5 cell-meta bug!) + no favicon + >30KB pad
            pad = "<!-- " + ("x" * 31000) + " -->"
            (root / "design" / "01-board-ref.html").write_text(
                "<!doctype html><html><head><style>"
                ":root{--bg:#F4F2ED;--sf:#FFFFFF;--ink:#181A1F;--ok:#0F6E6E;}"
                "@media (max-width:768px){table{display:block;}}</style></head><body>"
                "<table><thead><tr><th>Ref</th><th>Carrier</th><th>Actions</th></tr></thead>"
                "<tbody><tr><td>FD-1</td><td>Acme Freight</td><td><button>Inspect</button></td>"
                "<td class='cell-meta'>hidden mobile</td></tr></tbody></table>"
                f"{pad}</body></html>",
                encoding="utf-8",
            )
            p_bad = run_py(CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens", "--skip-impeccable")
            self.assertEqual(p_bad.returncode, 1)
            doc_bad = json.loads(p_bad.stdout)
            rules = {v["rule"] for v in doc_bad["violations"]}
            self.assertIn("table_column_mismatch", rules)
            self.assertTrue(any("favicon" in w.lower() for w in doc_bad["warnings"]), doc_bad["warnings"])
            self.assertTrue(any("recommended <= 25 kb" in w.lower() for w in doc_bad["warnings"]), doc_bad["warnings"])

            # 2. Fix table to 3 cells + colspan=3 form row + inline SVG favicon + compact size
            (root / "design" / "01-board-ref.html").write_text(
                "<!doctype html><html><head>"
                "<link rel='icon' href='data:image/svg+xml,<svg xmlns=\"http://www.w3.org/2000/svg\"/>'>"
                "<style>:root{--bg:#F4F2ED;--sf:#FFFFFF;--ink:#181A1F;--ok:#0F6E6E;}"
                "@media (max-width:768px){table{display:block;}}</style></head><body>"
                "<table><thead><tr><th>Ref</th><th>Carrier</th><th>Actions</th></tr></thead>"
                "<tbody><tr><td>FD-1</td><td>Cascade Lines<div class='mobile-meta'>BAY-01</div></td>"
                "<td><button>Inspect</button></td></tr>"
                "<tr><td colspan='3'>Inline delay form</td></tr></tbody></table></body></html>",
                encoding="utf-8",
            )
            p_clean = run_py(CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens", "--skip-impeccable")
            self.assertEqual(p_clean.returncode, 0, p_clean.stdout)
            self.assertEqual(json.loads(p_clean.stdout)["warnings"], [])

            # 3. Mock Impeccable CLI returning exit 2 with 1 primary + 1 advisory finding
            mock_py = root / "mock_impeccable.py"
            mock_py.write_text(
                "import json, sys\n"
                "print(json.dumps([\n"
                "  {'antipattern': 'side-tab', 'name': 'Side-tab', 'severity': 'warning', 'line': 12, 'snippet': '.card::before'},\n"
                "  {'antipattern': 'low-contrast', 'name': 'Low contrast', 'severity': 'advisory', 'line': 18, 'snippet': '4.3:1', 'advisory': True}\n"
                "]))\n"
                "sys.exit(2)\n",
                encoding="utf-8",
            )
            if os.name == "nt":
                mock_cli = root / "impeccable.cmd"
                mock_cli.write_text(f'@echo off\r\n"{sys.executable}" "{mock_py}" %*\r\n', encoding="utf-8")
            else:
                mock_cli = root / "impeccable"
                mock_cli.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{mock_py}" "$@"\n', encoding="utf-8")
                mock_cli.chmod(0o755)

            env = {**os.environ, "IMPECCABLE_BIN": str(mock_cli)}
            # Non-strict mode surfaces primary Impeccable finding as warning + populates structured JSON
            p_warn = subprocess.run(
                [sys.executable, str(CHECK_DESIGN_PY), td, "--feature", "01", "--strict-tokens"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(p_warn.returncode, 0, p_warn.stdout + p_warn.stderr)
            d_warn = json.loads(p_warn.stdout)
            self.assertEqual(len(d_warn["artifacts"][0]["impeccable"]["primary"]), 1)
            self.assertEqual(len(d_warn["artifacts"][0]["impeccable"]["advisory"]), 1)
            self.assertTrue(any("impeccable[side-tab]" in w for w in d_warn["warnings"]), d_warn["warnings"])

            # --strict-impeccable fails on unwaived primary finding
            p_strict = subprocess.run(
                [sys.executable, str(CHECK_DESIGN_PY), td, "--feature", "01", "--strict-tokens", "--strict-impeccable"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(p_strict.returncode, 1)
            self.assertIn("impeccable_detect", {v["rule"] for v in json.loads(p_strict.stdout)["violations"]})

    def test_orch_state_detect_init_update_approve_and_probe_preview(self) -> None:
        """v2.4.0: orch-state.py host detection, universal JSON state lifecycle, design approval, and HTTP preview probe."""
        import http.server
        import os
        import threading

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)

            # 1. Empty directory -> stage: empty, non-Hermes host detection
            clean_env = {
                k: v for k, v in os.environ.items()
                if not k.startswith(("HERMES_", "ORCA_", "T3CODE", "T3_CODE"))
            }
            p_empty = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", td],
                cwd=REPO_ROOT, env=clean_env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(p_empty.returncode, 0, p_empty.stderr)
            d_empty = json.loads(p_empty.stdout)
            self.assertEqual(d_empty["pipeline"]["stage"], "empty")
            self.assertEqual(d_empty["host"]["recommended_state_backend"], "universal-json")
            self.assertFalse(d_empty["host"]["hermes_kanban_active"])

            # Orca env detection
            orca_env = {**clean_env, "ORCA_CLI_COMMAND": "orca"}
            p_orca = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", td],
                cwd=REPO_ROOT, env=orca_env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(json.loads(p_orca.stdout)["host"]["detected"], "orca")
            self.assertEqual(json.loads(p_orca.stdout)["host"]["recommended_state_backend"], "universal-json")

            # Hermes Kanban env detection
            hermes_env = {**clean_env, "HERMES_KANBAN_TASK": "card-12"}
            p_hermes = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", td],
                cwd=REPO_ROOT, env=hermes_env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(json.loads(p_hermes.stdout)["host"]["detected"], "hermes")
            self.assertEqual(json.loads(p_hermes.stdout)["host"]["recommended_state_backend"], "hermes-kanban")

            # 2. Seed bundle with upfront-all design cadence and 2 specs (00 setup + 01 UI)
            (root / "context" / "feature-specs").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: impeccable-prototype\ndesign cadence: upfront-all\n",
                encoding="utf-8",
            )
            (root / "context" / "progress-tracker.md").write_text(
                "# Progress Tracker\n\n## Current Phase\nBuild\n\n## Current Goal\n00-setup\n\n"
                "## Completed\n- None\n\n## In Progress\n- None\n\n## Next Up\n- 00-setup\n- 01-ui\n",
                encoding="utf-8",
            )
            (root / "context" / "feature-specs" / "00-setup.md").write_text(
                "# 00 Setup\n\n## Depends-On\nnone\n", encoding="utf-8"
            )
            (root / "context" / "feature-specs" / "01-ui.md").write_text(
                "# 01 UI\n\n## Depends-On\n00\n\n## Design Reference\nMain dashboard 1360px + 390px.\n",
                encoding="utf-8",
            )

            p_det2 = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", td],
                cwd=REPO_ROOT, env=clean_env, capture_output=True, text=True, encoding="utf-8", timeout=30,
            )
            d2 = json.loads(p_det2.stdout)
            self.assertEqual(d2["pipeline"]["stage"], "needs-upfront-design")
            self.assertEqual(d2["design"]["cadence"], "upfront-all")
            self.assertEqual(d2["design"]["undesigned_ui_features"], ["01"])

            # 3. init + approve-design refuses before artifacts exist
            p_init = run_py(
                ORCH_STATE_PY, "init", td, "--host", "orca", "--delegation", "native-subagent",
                "--milestone", "m1-demo", "--concurrency", "2",
            )
            self.assertEqual(p_init.returncode, 0, p_init.stderr)
            self.assertTrue((root / "context" / ".orchestrator-state.json").is_file())

            p_ap_fail = run_py(ORCH_STATE_PY, "approve-design", td, "--feature", "01")
            self.assertEqual(p_ap_fail.returncode, 1)
            self.assertIn("01", json.loads(p_ap_fail.stdout)["missing_artifacts"])

            # Create design artifacts, then approve-design succeeds
            (root / "design" / "01-ui.md").write_text("# Design 01\ndesign backend: impeccable-prototype\n", encoding="utf-8")
            (root / "design" / "01-ui-ref.html").write_text("<html><body>ok</body></html>", encoding="utf-8")
            p_ap_ok = run_py(ORCH_STATE_PY, "approve-design", td, "--feature", "all", "--note", "Approved by engineer")
            self.assertEqual(p_ap_ok.returncode, 0, p_ap_ok.stdout)
            self.assertEqual(json.loads(p_ap_ok.stdout)["approved"], ["01"])

            # 4. update + status persistence
            p_up = run_py(
                ORCH_STATE_PY, "update", td, "--feature", "00", "--status", "in_progress",
                "--session-id", "ses_demo_00", "--preview-url", "http://127.0.0.1:3099",
                "--dev-creds", "demo@local / demo1234",
            )
            self.assertEqual(p_up.returncode, 0, p_up.stderr)
            p_st = run_py(ORCH_STATE_PY, "status", td)
            self.assertEqual(p_st.returncode, 0, p_st.stderr)
            st_doc = json.loads(p_st.stdout)
            self.assertEqual(st_doc["features"]["00"]["session_id"], "ses_demo_00")
            self.assertEqual(st_doc["summary"]["unapproved_designs"], [])
            self.assertEqual(st_doc["preview"]["dev_credentials"], "demo@local / demo1234")

            # 5. Live HTTP probe-preview against ephemeral local server
            class QuietHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(b"<h1>Live Preview</h1>")
                def log_message(self, format, *args):
                    pass

            srv = http.server.HTTPServer(("127.0.0.1", 0), QuietHandler)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                p_live = run_py(ORCH_STATE_PY, "probe-preview", "--url", f"http://127.0.0.1:{port}")
                self.assertEqual(p_live.returncode, 0, p_live.stdout)
                self.assertTrue(json.loads(p_live.stdout)["ok"])
            finally:
                srv.shutdown()
                srv.server_close()

            p_dead = run_py(ORCH_STATE_PY, "probe-preview", "--url", f"http://127.0.0.1:{port}", "--timeout", "1")
            self.assertEqual(p_dead.returncode, 1)
            self.assertFalse(json.loads(p_dead.stdout)["ok"])

    def test_verify_gate_upfront_all_design_cadence_approval_and_state_exemption(self) -> None:
        """v2.4.0: upfront-all blocks coding until all UI designs exist & are approved; .orchestrator-state.json is exempt from forgery."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "ci@test.local"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "CI"], cwd=root, check=True)

            (root / "context" / "feature-specs").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: impeccable-prototype\ndesign cadence: upfront-all\n",
                encoding="utf-8",
            )
            (root / "context" / "progress-tracker.md").write_text(
                "# Progress Tracker\n\n"
                "## Current Phase\nBuild\n\n"
                "## Current Goal\n00-setup\n\n"
                "## Models\n- build: model-a\n- review: model-b\n\n"
                "## Design\n- None\n\n"
                "## Completed\n- None\n\n"
                "## In Progress\n- None\n\n"
                "## Next Up\n- 00-setup\n- 01-ui\n\n"
                "## Open Questions\n- None\n\n"
                "## Architecture Decisions\n- None\n\n"
                "## Session Notes\n- Bootstrapped\n\n"
                "## Context Bundle State\n"
                "- _`context/ui-context.md` — exists — `/selcy-sdd`_\n",
                encoding="utf-8",
            )
            (root / "context" / "feature-specs" / "00-setup.md").write_text(
                "# 00 Setup\n\n## Depends-On\nnone\n", encoding="utf-8"
            )
            (root / "context" / "feature-specs" / "01-ui.md").write_text(
                "# 01 UI\n\n## Depends-On\n00\n\n## Design Reference\nMain dashboard 1360px + 390px.\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "chore: seed"], cwd=root, check=True)

            # 1. upfront-all blocks even non-UI feature 00 while UI feature 01 has no prototype
            p_blk0 = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "00")
            self.assertEqual(p_blk0.returncode, 1)
            errs0 = json.loads(p_blk0.stdout)["errors"]
            self.assertTrue(any("upfront-all" in e and "01" in e for e in errs0), errs0)

            # 2. Add design artifacts + tracker entry + orch-state (unapproved) -> STILL blocked until approved!
            (root / "design" / "01-ui.md").write_text(
                "# Design 01\ndesign backend: impeccable-prototype\n", encoding="utf-8"
            )
            (root / "design" / "01-ui-ref.html").write_text("<html><body>ok</body></html>", encoding="utf-8")
            (root / "design" / "01-ui.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            tracker = (root / "context" / "progress-tracker.md").read_text(encoding="utf-8")
            (root / "context" / "progress-tracker.md").write_text(
                tracker.replace("## Design\n- None", "## Design\n- _feature 01 designed, artifacts at design/01-ui.md_"),
                encoding="utf-8",
            )
            run_py(ORCH_STATE_PY, "init", td)

            p_unapp = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "00")
            self.assertEqual(p_unapp.returncode, 1)
            self.assertTrue(
                any("not been approved" in e for e in json.loads(p_unapp.stdout)["errors"]),
                p_unapp.stdout,
            )

            # 3. Approve design -> pre-build passes for both 00 and 01
            self.assertEqual(run_py(ORCH_STATE_PY, "approve-design", td, "--feature", "all").returncode, 0)
            p_ok = run_py(VERIFY_GATE_PY, td, "--mode", "pre-build", "--feature", "00")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)

            # 4. post-build must NOT flag untracked context/.orchestrator-state.json as dirty/forged contract
            tracker2 = (root / "context" / "progress-tracker.md").read_text(encoding="utf-8")
            (root / "context" / "progress-tracker.md").write_text(
                tracker2.replace("## Completed\n- None", "## Completed\n- `00-setup` — done"),
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "context/progress-tracker.md", "design"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "feat: complete 00"], cwd=root, check=True)
            subprocess.run(["git", "tag", "feat-00"], cwd=root, check=True)
            # context/.orchestrator-state.json remains untracked on disk
            p_post = run_py(VERIFY_GATE_PY, td, "--mode", "post-build", "--feature", "00", "--review-scope", "defer")
            self.assertEqual(p_post.returncode, 0, p_post.stdout)

    def test_check_design_artifact_live_css_parity_and_live_screenshots(self) -> None:
        """v2.4.0: --verify-live-css detects drifted/slop live styles and passes on matching tokens + live screenshots."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "context").mkdir(parents=True)
            (root / "design").mkdir(parents=True)
            (root / "public").mkdir(parents=True)
            (root / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: static-html-fallback\n"
                "Palette: `#F4F2ED`, `#FFFFFF`, `#181A1F`, `#0F6E6E`.\n",
                encoding="utf-8",
            )
            (root / "design" / "01-board.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            (root / "design" / "01-board.md").write_text(
                "# Design 01 — Board\n\ndesign backend: static-html-fallback\n\n"
                "## Frame index\n- `01-board-ref.html`\n\n## Tokens used\n- `#F4F2ED`, `#FFFFFF`, `#181A1F`, `#0F6E6E`\n\n"
                "## Intentional cross-breakpoint differences\n- Stack on mobile.\n\n## Ready-made components\n- None.\n\n"
                "## References used\n- Built-in grid.\n\n## Undrawn states\n- Loading.\n\n"
                "## Artifact locations\n- `design/01-board-ref.html`, `design/01-board.png`\n",
                encoding="utf-8",
            )
            (root / "design" / "01-board-ref.html").write_text(
                "<!doctype html><html><head>"
                "<link rel='icon' href='data:image/svg+xml,<svg xmlns=\"http://www.w3.org/2000/svg\"/>'>"
                "<style>:root{--bg:#F4F2ED;--sf:#FFFFFF;--ink:#181A1F;--ok:#0F6E6E;}"
                "@media (max-width:768px){body{padding:8px;}}</style></head><body><main>Board</main></body></html>",
                encoding="utf-8",
            )

            # 1. Live CSS ignores prototype tokens and uses AI default indigo slop -> FAIL
            (root / "public" / "styles.css").write_text(
                "body { background: #111111; color: #6366f1; }\n", encoding="utf-8"
            )
            p_drift = run_py(
                CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens",
                "--verify-live-css", "public", "--check-live-screenshots",
            )
            self.assertEqual(p_drift.returncode, 1)
            doc_drift = json.loads(p_drift.stdout)
            drift_rules = {v["rule"] for v in doc_drift["violations"]}
            self.assertIn("live_token_parity", drift_rules)
            self.assertIn("live_unratified_purple", drift_rules)
            self.assertTrue(any("live*.png" in e for e in doc_drift["errors"]), doc_drift["errors"])

            # 2. Live CSS uses ratified prototype tokens + live screenshot exists -> PASS
            (root / "public" / "styles.css").write_text(
                ":root { --bg: #F4F2ED; --sf: #FFFFFF; --ink: #181A1F; --ok: #0F6E6E; }\n",
                encoding="utf-8",
            )
            (root / "design" / "01-board-live-desktop.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            p_match = run_py(
                CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens",
                "--verify-live-css", "public", "--check-live-screenshots",
            )
            self.assertEqual(p_match.returncode, 0, p_match.stdout)
            doc_match = json.loads(p_match.stdout)
            self.assertEqual(doc_match["live_token_parity"]["ratio"], 1.0)
            self.assertEqual(doc_match["png_count"], 1)
            self.assertEqual(doc_match["live_png_count"], 1)

            # 3. Even without --check-live-screenshots, live PNGs must not inflate png_count or hide in live_png_count=0
            (root / "design" / "01-board-live-mobile.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            (root / "design" / "01-board-delivery.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
            p_counts = run_py(CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens", "--verify-live-css", "public")
            self.assertEqual(p_counts.returncode, 0, p_counts.stdout)
            doc_counts = json.loads(p_counts.stdout)
            self.assertEqual(doc_counts["png_count"], 2)       # 01-board.png + 01-board-delivery.png
            self.assertEqual(doc_counts["live_png_count"], 2)  # live-desktop + live-mobile

            # 4. Missing prototype PNG must still fail even when a live PNG exists, and 'live' inside slug is prototype
            (root / "design" / "01-board.png").unlink()
            (root / "design" / "01-board-delivery.png").unlink()
            p_missing_proto = run_py(CHECK_DESIGN_PY, td, "--feature", "01", "--strict-tokens")
            self.assertEqual(p_missing_proto.returncode, 1)
            self.assertTrue(
                any("Missing PNG screenshot" in e for e in json.loads(p_missing_proto.stdout)["errors"]),
                p_missing_proto.stdout,
            )

            mod = load_module("check_design_artifact_v242", CHECK_DESIGN_PY)
            self.assertFalse(mod.is_live_screenshot(pathlib.Path("03-live-feed.png"), "03-live-feed"))
            self.assertFalse(mod.is_live_screenshot(pathlib.Path("03-live-feed-mobile.png"), "03-live-feed"))
            self.assertTrue(mod.is_live_screenshot(pathlib.Path("03-live-feed-live-desktop.png"), "03-live-feed"))
            self.assertFalse(mod.is_live_screenshot(pathlib.Path("03-delivery-desktop.png"), "03-delivery"))


class TestInstallAgents(unittest.TestCase):
    """v2.6.0: model-neutral agents/*.md rendered cleanly by scripts/install-agents.mjs."""

    INSTALL_MJS = REPO_ROOT / "scripts" / "install-agents.mjs"

    def _run_node(self, *args: str) -> subprocess.CompletedProcess:
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available on PATH")
        return subprocess.run(
            [node, str(self.INSTALL_MJS), *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )

    def test_renders_all_four_targets_and_enforces_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            cfg_path = root / "agents.json"
            cfg = {
                "opencode": {
                    "selcy": {"model": "prov/orch", "effort": "medium"},
                    "selcy-builder": {"model": "prov/build", "effort": "medium"},
                    "selcy-reviewer": {"model": "prov/review", "effort": "high"},
                    "selcy-designer": {"model": "prov/design", "effort": "medium"},
                },
                "claude": {
                    "selcy-builder": {"model": "sonnet", "effort": "medium"},
                    "selcy-reviewer": {"model": "opus", "effort": "high"},
                    "selcy-designer": {"model": "sonnet", "effort": "medium"},
                },
                "codex": {
                    "selcy-reviewer": {"effort": "high"},
                },
                "antigravity": {
                    "selcy": {"model": "inherit", "effort": "medium"},
                    "selcy-builder": {"model": "inherit", "effort": "medium"},
                    "selcy-reviewer": {"model": "pro", "effort": "high"},
                    "selcy-designer": {"model": "inherit", "effort": "medium"},
                },
            }
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

            # 1. OpenCode renders all 4 with variant & safe *.env ordering
            oc_dir = root / "oc"
            p_oc = self._run_node("--target", "opencode", "--dest-dir", str(oc_dir), "--config", str(cfg_path))
            self.assertEqual(p_oc.returncode, 0, p_oc.stderr)
            rev_oc = (oc_dir / "selcy-reviewer.md").read_text(encoding="utf-8")
            self.assertIn("generated by selcy install-agents", rev_oc)
            self.assertIn("variant: high", rev_oc)
            self.assertLess(rev_oc.index('"*.env.*"'), rev_oc.index('"*.env.example"'))
            self.assertIn('action: "edit"', rev_oc)
            self.assertIn('effect: deny', rev_oc)
            self.assertIn('effect: allow', rev_oc)
            selcy_oc = (oc_dir / "selcy.md").read_text(encoding="utf-8")
            self.assertIn("mode: primary", selcy_oc)
            self.assertIn("effect: ask", selcy_oc)

            # 2. Claude renders 3 subagents (skips primary) with disallowedTools on reviewer
            cl_dir = root / "cl"
            p_cl = self._run_node("--target", "claude", "--dest-dir", str(cl_dir), "--config", str(cfg_path))
            self.assertEqual(p_cl.returncode, 0, p_cl.stderr)
            self.assertFalse((cl_dir / "selcy.md").exists())
            rev_cl = (cl_dir / "selcy-reviewer.md").read_text(encoding="utf-8")
            self.assertIn("effort: high", rev_cl)
            self.assertIn("disallowedTools:", rev_cl)
            self.assertIn("- Edit", rev_cl)
            self.assertIn("- Write", rev_cl)

            # 3. Codex renders TOML with sandbox_mode = "read-only" on reviewer
            cx_dir = root / "cx"
            p_cx = self._run_node("--target", "codex", "--dest-dir", str(cx_dir), "--config", str(cfg_path))
            self.assertEqual(p_cx.returncode, 0, p_cx.stderr)
            rev_cx = (cx_dir / "selcy-reviewer.toml").read_text(encoding="utf-8")
            self.assertIn("# generated by selcy install-agents", rev_cx)
            self.assertIn('sandbox_mode = "read-only"', rev_cx)
            self.assertIn('model_reasoning_effort = "high"', rev_cx)

            # 4. Antigravity renders all 4 with mainAgent/subagent & read-only tools omitting edit_file/write_file
            ag_dir = root / "ag"
            p_ag = self._run_node("--target", "antigravity", "--dest-dir", str(ag_dir), "--config", str(cfg_path))
            self.assertEqual(p_ag.returncode, 0, p_ag.stderr)
            selcy_ag = (ag_dir / "selcy.md").read_text(encoding="utf-8")
            self.assertIn("mainAgent: true", selcy_ag)
            self.assertIn("subagent: false", selcy_ag)
            rev_ag = (ag_dir / "selcy-reviewer.md").read_text(encoding="utf-8")
            self.assertIn("mainAgent: false", rev_ag)
            self.assertIn("subagent: true", rev_ag)
            self.assertIn("commandExecutionPolicy: sandbox", rev_ag)
            self.assertIn("effort: high", rev_ag)
            self.assertIn("- read_file", rev_ag)
            self.assertNotIn("edit_file", rev_ag)
            self.assertNotIn("write_file", rev_ag)

            # 5. Refuse manual file overwrite without --force; --uninstall preserves manual file
            manual = ag_dir / "selcy-designer.md"
            manual.write_text("---\nname: selcy-designer\n---\nHand-edited!\n", encoding="utf-8")
            p_skip = self._run_node("--target", "antigravity", "--dest-dir", str(ag_dir), "--config", str(cfg_path))
            self.assertEqual(p_skip.returncode, 0, p_skip.stderr)
            self.assertIn("Hand-edited!", manual.read_text(encoding="utf-8"))
            p_un = self._run_node("--target", "antigravity", "--dest-dir", str(ag_dir), "--uninstall")
            self.assertEqual(p_un.returncode, 0, p_un.stderr)
            self.assertTrue(manual.exists())
            self.assertFalse((ag_dir / "selcy-reviewer.md").exists())

            # 6. --force replaces manual file
            p_force = self._run_node("--target", "antigravity", "--dest-dir", str(ag_dir), "--config", str(cfg_path), "--force")
            self.assertEqual(p_force.returncode, 0, p_force.stderr)
            self.assertIn("generated by selcy install-agents", manual.read_text(encoding="utf-8"))

            # 7. Refuse same build & review model unless --allow-same-model-review
            bad_cfg = root / "bad.json"
            bad_cfg.write_text(json.dumps({
                "opencode": {
                    "selcy": {"model": "prov/orch"},
                    "selcy-builder": {"model": "prov/same"},
                    "selcy-reviewer": {"model": "prov/same"},
                    "selcy-designer": {"model": "prov/design"},
                }
            }), encoding="utf-8")
            p_bad = self._run_node("--target", "opencode", "--dest-dir", str(root / "oc2"), "--config", str(bad_cfg), "--dry-run")
            self.assertNotEqual(p_bad.returncode, 0)
            self.assertIn("matches selcy-builder.model", p_bad.stderr)
            p_allow = self._run_node(
                "--target", "opencode", "--dest-dir", str(root / "oc2"),
                "--config", str(bad_cfg), "--dry-run", "--allow-same-model-review",
            )
            self.assertEqual(p_allow.returncode, 0, p_allow.stderr)

            # 8. Refuse missing OpenCode model config
            empty_cfg = root / "empty.json"
            empty_cfg.write_text("{}", encoding="utf-8")
            p_miss = self._run_node("--target", "opencode", "--dest-dir", str(root / "oc3"), "--config", str(empty_cfg), "--dry-run")
            self.assertNotEqual(p_miss.returncode, 0)
            self.assertIn("requires an explicit model", p_miss.stderr)


class TestV261RealCaseImprovements(unittest.TestCase):
    """Regression tests from the live 18-spec Creadra production run."""

    def test_default_upfront_all_cadence_and_design_backend_detection_choices(self) -> None:
        import os

        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "context" / "feature-specs").mkdir(parents=True)
            write_tracker(proj)
            (proj / "context" / "ui-context.md").write_text("# UI Context\n\nTokens here.\n", encoding="utf-8")
            (proj / "context" / "feature-specs" / "01-ui.md").write_text(
                "# 01\n\n## Goal\nUI.\n\n## Design Reference\nScreens: Login (1360, 390).\n",
                encoding="utf-8",
            )

            # 1. init without --design-cadence or ui-context cadence defaults to upfront-all
            p_init = run_py(ORCH_STATE_PY, "init", str(proj))
            self.assertEqual(p_init.returncode, 0, p_init.stdout + p_init.stderr)
            d_init = json.loads(p_init.stdout)
            self.assertEqual(d_init["state"]["design_cadence"], "upfront-all")

            # 2. Condition A: Open Design MCP detected -> offers open-design AND local alternatives
            od_home = pathlib.Path(td) / "home-od"
            (od_home / "open-design" / ".od").mkdir(parents=True)
            env_a = os.environ.copy()
            env_a["SELCY_OPEN_DESIGN_MCP"] = "1"
            env_a["OD_DATA_DIR"] = str(od_home / "open-design" / ".od")
            p_det_a = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", str(proj)],
                capture_output=True, text=True, encoding="utf-8", env=env_a, timeout=30,
            )
            self.assertEqual(p_det_a.returncode, 0, p_det_a.stdout + p_det_a.stderr)
            det_a = json.loads(p_det_a.stdout)["design"]
            self.assertTrue(det_a["open_design_detected"])
            expected_od = "open-design-windows" if os.name == "nt" else "open-design"
            self.assertEqual(det_a["recommended_backend"], expected_od)
            self.assertIn(expected_od, det_a["available_options"])
            self.assertIn("impeccable-prototype", det_a["available_options"])
            self.assertIn("static-html-fallback", det_a["available_options"])
            self.assertIn("declined", det_a["available_options"])

            # 3. Condition B: Open Design MCP NOT detected -> recommends local backend & lists choices
            clean_home = pathlib.Path(td) / "home-clean"
            clean_home.mkdir()
            env_b = os.environ.copy()
            env_b["SELCY_OPEN_DESIGN_MCP"] = "0"
            env_b.pop("OD_DATA_DIR", None)
            env_b.pop("OD_DAEMON_URL", None)
            env_b["HOME"] = str(clean_home)
            env_b["USERPROFILE"] = str(clean_home)
            env_b["PATH"] = ""
            env_b.pop("IMPECCABLE_BIN", None)
            p_det_b = subprocess.run(
                [sys.executable, str(ORCH_STATE_PY), "detect", str(proj)],
                capture_output=True, text=True, encoding="utf-8", env=env_b, timeout=30,
            )
            self.assertEqual(p_det_b.returncode, 0, p_det_b.stdout + p_det_b.stderr)
            det_b = json.loads(p_det_b.stdout)["design"]
            self.assertFalse(det_b["open_design_detected"])
            self.assertIn(det_b["recommended_backend"], ("impeccable-prototype", "static-html-fallback"))
            self.assertEqual(det_b["available_options"][0], "impeccable-prototype")
            self.assertIn("static-html-fallback", det_b["available_options"])

    def test_annotated_none_design_reference_and_live_needs_design_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "context" / "feature-specs").mkdir(parents=True)
            init_git_repo(proj)
            write_tracker(proj, next_up="- `04a-ai`\n- `04b-pricing`\n- `05-ui`", goal="04a-ai")
            (proj / "context" / "ui-context.md").write_text(
                "# UI Context\n\ndesign backend: static-html-fallback\ndesign cadence: per-feature\n",
                encoding="utf-8",
            )
            (proj / "context" / "testing-standards.md").write_text("# Testing\n", encoding="utf-8")
            (proj / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")

            spec_04a = proj / "context" / "feature-specs" / "04a-ai.md"
            spec_04a.write_text(
                "# 04a\n\n## Goal\nAI.\n\n## Depends On\nNone.\n\n## Touches\n`src/ai/`\n\n"
                "## Design Reference\n\nNone. (Design-first project; this feature has no UI surface — server/job contracts only.)\n",
                encoding="utf-8",
            )
            spec_04b = proj / "context" / "feature-specs" / "04b-pricing.md"
            spec_04b.write_text(
                "# 04b\n\n## Goal\nPricing.\n\n## Depends On\nNone.\n\n## Touches\n`src/pricing/`\n\n"
                "## Design Reference\n\n- N/A — pure domain contract.\n",
                encoding="utf-8",
            )
            spec_05 = proj / "context" / "feature-specs" / "05-ui.md"
            spec_05.write_text(
                "# 05\n\n## Goal\nUI.\n\n## Depends On\nNone.\n\n## Touches\n`src/ui/`\n\n"
                "## Design Reference\n\nNone of the legacy screens; render new Proposal screen (1360, 390).\n",
                encoding="utf-8",
            )
            git(proj, "add", ".")
            git(proj, "commit", "-m", "chore: seed")

            # wave-plan, orch-state, and verify-gate must agree: 04a & 04b = False, 05 = True
            wp = json.loads(run_py(WAVE_PLAN_PY, str(proj)).stdout)
            by_id = {iss["id"]: iss["needs_design"] for w in wp["waves"] for iss in w["issues"]}
            self.assertEqual(by_id, {"04a": False, "04b": False, "05": True})

            st = json.loads(run_py(ORCH_STATE_PY, "init", str(proj), "--design-cadence", "per-feature").stdout)["state"]
            self.assertFalse(st["features"]["04a"]["needs_design"])
            self.assertFalse(st["features"]["04b"]["needs_design"])
            self.assertTrue(st["features"]["05"]["needs_design"])

            vg_04a = run_py(VERIFY_GATE_PY, str(proj), "--mode", "pre-build", "--feature", "04a")
            self.assertEqual(vg_04a.returncode, 0, vg_04a.stdout + vg_04a.stderr)

            # Live refresh: if 05-ui is later edited to "None. (deferred UI)", status & update refresh needs_design
            spec_05.write_text(
                "# 05\n\n## Goal\nAPI.\n\n## Design Reference\n\n_None._ (moved UI to 05b)\n",
                encoding="utf-8",
            )
            st_live = json.loads(run_py(ORCH_STATE_PY, "status", str(proj)).stdout)
            self.assertFalse(st_live["features"]["05"]["needs_design"])
            self.assertEqual(st_live["summary"]["unapproved_designs"], [])
            up_live = json.loads(run_py(ORCH_STATE_PY, "update", str(proj), "--feature", "05", "--note", "refreshed").stdout)["state"]
            self.assertFalse(up_live["features"]["05"]["needs_design"])

    def test_verify_gate_models_single_line_italic_and_sdd_template_three_bullets(self) -> None:
        tpl_tracker = (
            REPO_ROOT / "skills" / "software-engineer" / "selcy-sdd" / "templates" / "progress-tracker.md"
        ).read_text(encoding="utf-8")
        self.assertIn("- build: <MODEL>", tpl_tracker)
        self.assertIn("- review: <MODEL>", tpl_tracker)
        self.assertIn("- test: <MODEL>", tpl_tracker)

        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "context" / "feature-specs").mkdir(parents=True)
            init_git_repo(proj)
            (proj / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (proj / "context" / "testing-standards.md").write_text("# Testing\n", encoding="utf-8")
            (proj / "context" / "feature-specs" / "01-core.md").write_text(
                "# 01\n\n## Goal\nCore.\n", encoding="utf-8",
            )
            # Legacy single-line italic Models format produced in Creadra commit 27db716
            write_tracker(
                proj,
                next_up="- `01-core`",
                goal="01-core",
                models="_build: opencode/muse-ember-1.1-free — review: omniroute/claude-g5.3-flash — test: opencode/muse-ember-1.1-free_\n",
            )
            git(proj, "add", ".")
            git(proj, "commit", "-m", "chore: seed")

            p_ok = run_py(VERIFY_GATE_PY, str(proj), "--mode", "pre-build", "--feature", "01")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)

            # Same-model inline must STILL fail pre-build
            write_tracker(
                proj,
                next_up="- `01-core`",
                goal="01-core",
                models="_build: omniroute/same-v1 — review: omniroute/same-v1 — test: omniroute/same-v1_\n",
            )
            git(proj, "add", ".")
            git(proj, "commit", "-m", "chore: same model")
            p_same = run_py(VERIFY_GATE_PY, str(proj), "--mode", "pre-build", "--feature", "01")
            self.assertNotEqual(p_same.returncode, 0)
            self.assertIn("same model", p_same.stdout)

    def test_link_design_artifact_copies_external_file_inside_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            od_dir = base / "external-od"
            od_dir.mkdir()
            ext_html = od_dir / "login.html"
            ext_html.write_text("<!doctype html><html><body><h1>Login</h1></body></html>", encoding="utf-8")

            proj = base / "git-app"
            proj.mkdir()
            init_git_repo(proj)

            p = run_py(
                LINK_DESIGN_PY,
                "--project-dir", str(proj),
                "--resolved-dir", str(od_dir),
                "--artifact", "login.html",
                "--link-name", "01-login-ref.html",
            )
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            out = json.loads(p.stdout)
            dest = proj / "design" / "01-login-ref.html"
            self.assertEqual(out["mode"], "copied_external_git_safe")
            self.assertTrue(dest.is_file())
            self.assertFalse(dest.is_symlink())
            self.assertIn("<h1>Login</h1>", dest.read_text(encoding="utf-8"))

    def test_codebase_map_prioritizes_shared_exports_and_skips_tests_and_context(self) -> None:
        self.assertTrue(CODEBASE_MAP_PY.is_file(), f"Missing {CODEBASE_MAP_PY}")
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "src" / "core" / "auth").mkdir(parents=True)
            (proj / "src" / "modules" / "pricing").mkdir(parents=True)
            (proj / "test").mkdir(parents=True)
            (proj / "context").mkdir(parents=True)
            init_git_repo(proj)

            (proj / "src" / "core" / "auth" / "session.ts").write_text(
                "export async function getSession() { return null; }\n"
                "export type AuthUser = { id: string };\n"
                "function _internalOnly() {}\n",
                encoding="utf-8",
            )
            (proj / "src" / "modules" / "pricing" / "calc.py").write_text(
                "class PricingEngine:\n    pass\n\ndef compute_total(x):\n    return x\n",
                encoding="utf-8",
            )
            (proj / "src" / "modules" / "pricing" / "calc.test.ts").write_text(
                "export function shouldNotAppearInMap() {}\n",
                encoding="utf-8",
            )
            (proj / "test" / "helper.ts").write_text(
                "export function testFixtureShouldSkip() {}\n",
                encoding="utf-8",
            )
            git(proj, "add", ".")
            git(proj, "commit", "-m", "seed code")

            p = run_py(CODEBASE_MAP_PY, str(proj))
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("src/core/auth/: getSession, AuthUser", p.stdout)
            self.assertIn("src/modules/pricing/: PricingEngine, compute_total", p.stdout)
            self.assertNotIn("shouldNotAppearInMap", p.stdout)
            self.assertNotIn("testFixtureShouldSkip", p.stdout)
            self.assertNotIn("_internalOnly", p.stdout)
            # Shared core/ directory appears before feature modules/
            self.assertLess(p.stdout.index("src/core/auth/"), p.stdout.index("src/modules/pricing/"))

            p_json = run_py(CODEBASE_MAP_PY, str(proj), "--json")
            self.assertEqual(p_json.returncode, 0, p_json.stdout + p_json.stderr)
            d_json = json.loads(p_json.stdout)
            self.assertTrue(d_json["ok"])
            self.assertGreaterEqual(len(d_json["directories"]), 2)


class TestV262LiveAuditFixes(unittest.TestCase):
    """Regression tests from the second live Creadra monitoring pass (v2.6.2)."""

    def test_verify_gate_context_warn_uses_milestone_branch_not_main(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "context" / "feature-specs").mkdir(parents=True)
            (proj / "src").mkdir(parents=True)
            init_git_repo(proj)
            (proj / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (proj / "context" / "testing-standards.md").write_text("# Testing\n", encoding="utf-8")
            (proj / "context" / "ui-context.md").write_text("# UI\n\ndesign cadence: upfront-all\n", encoding="utf-8")
            (proj / "context" / "architecture-context.md").write_text("# Arch\n", encoding="utf-8")
            (proj / "context" / "feature-specs" / "01-prior.md").write_text("# 01\n\n## Goal\nPrior.\n", encoding="utf-8")
            (proj / "context" / "feature-specs" / "02-next.md").write_text(
                "# 02\n\n## Goal\nNext.\n\n## Touches\n- `src/next.ts`\n", encoding="utf-8",
            )
            write_tracker(proj, next_up="- `01-prior`\n- `02-next`", goal="01-prior")
            git(proj, "add", ".")
            git(proj, "commit", "-m", "chore: seed")

            # Milestone branch carries prior features' context/ edits (like feat-04a/ui-context)
            git(proj, "checkout", "-b", "milestone/m1")
            (proj / "context" / "ui-context.md").write_text("# UI\n\ndesign cadence: upfront-all\nprimary: #112233\n", encoding="utf-8")
            (proj / "context" / "architecture-context.md").write_text("# Arch\n\nDB: Postgres 16\n", encoding="utf-8")
            git(proj, "add", ".")
            git(proj, "commit", "-m", "feat(01): prior context updates")
            p_init = run_py(ORCH_STATE_PY, "init", str(proj), "--milestone", "m1")
            self.assertEqual(p_init.returncode, 0, p_init.stdout + p_init.stderr)
            git(proj, "add", "context/.orchestrator-state.json")
            git(proj, "commit", "-m", "chore: init state")

            # Feature 02 branches off milestone/m1 and edits ONLY src/next.ts + tracker
            git(proj, "checkout", "-b", "feat/02-next")
            (proj / "src" / "next.ts").write_text("export const nextVal = 1;\n", encoding="utf-8")
            write_tracker(proj, completed="- Feature 02: 02-next — Completed", next_up="None.", goal="02-next")
            git(proj, "add", ".")
            git(proj, "commit", "-m", "feat(02): next feature")

            # Both explicit --milestone m1 and auto-detected milestone from state.json produce ZERO prior-context warnings
            for extra in (["--milestone", "m1"], []):
                p_clean = run_py(
                    VERIFY_GATE_PY, str(proj), "--mode", "post-build", "--feature", "02",
                    "--review-scope", "defer", *extra,
                )
                self.assertEqual(p_clean.returncode, 0, p_clean.stdout + p_clean.stderr)
                doc = json.loads(p_clean.stdout)
                ctx_warns = [w for w in doc["warnings"] if "Committed context/ contract change" in w]
                self.assertEqual(ctx_warns, [], f"Unexpected false-positive warnings for extra={extra}: {ctx_warns}")

            # Editing context/ui-context.md INSIDE feat/02-next must STILL warn (and NOT blame architecture-context.md)
            (proj / "context" / "ui-context.md").write_text("# UI\n\ndesign cadence: upfront-all\nprimary: #445566\n", encoding="utf-8")
            git(proj, "add", "context/ui-context.md")
            git(proj, "commit", "-m", "chore: unauthorized ui-context edit")
            p_warn = run_py(
                VERIFY_GATE_PY, str(proj), "--mode", "post-build", "--feature", "02",
                "--review-scope", "defer", "--milestone", "m1",
            )
            self.assertEqual(p_warn.returncode, 0, p_warn.stdout + p_warn.stderr)
            ctx_warns2 = [w for w in json.loads(p_warn.stdout)["warnings"] if "Committed context/ contract change" in w]
            self.assertEqual(len(ctx_warns2), 1, ctx_warns2)
            self.assertIn("context/ui-context.md", ctx_warns2[0])
            self.assertNotIn("context/architecture-context.md", ctx_warns2[0])

    def test_orch_state_tracks_design_session_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "app"
            (proj / "context" / "feature-specs").mkdir(parents=True)
            write_tracker(proj)
            (proj / "context" / "feature-specs" / "01-ui.md").write_text(
                "# 01\n\n## Goal\nUI.\n\n## Design Reference\nScreens: Home (1360, 390).\n",
                encoding="utf-8",
            )
            p_init = run_py(ORCH_STATE_PY, "init", str(proj))
            self.assertEqual(p_init.returncode, 0, p_init.stdout + p_init.stderr)
            st0 = json.loads(p_init.stdout)["state"]
            self.assertIn("design_session_id", st0["features"]["01"])
            self.assertIsNone(st0["features"]["01"]["design_session_id"])

            p_up = run_py(
                ORCH_STATE_PY, "update", str(proj),
                "--feature", "01", "--status", "designing",
                "--design-session-id", "ses_design_01",
            )
            self.assertEqual(p_up.returncode, 0, p_up.stdout + p_up.stderr)
            f01 = json.loads(p_up.stdout)["state"]["features"]["01"]
            self.assertEqual(f01["design_session_id"], "ses_design_01")
            self.assertIsNone(f01["session_id"])
            self.assertIsNone(f01["note"])

            # Re-init preserves design_session_id
            p_reinit = run_py(ORCH_STATE_PY, "init", str(proj))
            self.assertEqual(p_reinit.returncode, 0, p_reinit.stdout + p_reinit.stderr)
            self.assertEqual(json.loads(p_reinit.stdout)["state"]["features"]["01"]["design_session_id"], "ses_design_01")

            p_st = run_py(ORCH_STATE_PY, "status", str(proj))
            self.assertEqual(p_st.returncode, 0, p_st.stdout + p_st.stderr)
            self.assertEqual(json.loads(p_st.stdout)["features"]["01"]["design_session_id"], "ses_design_01")


if __name__ == "__main__":
    unittest.main(verbosity=2)
