# CI/CD Pipeline Generation and Branch Protection (`/selcy-deploy ci`)

Local gates only protect work when the engineer or agent remembers to run them. Running the exact same checks in CI makes CI the impartial third party that cannot be talked past.

## Generating the Workflow

Run [generate-ci.py](../scripts/generate-ci.py) in dry-run mode first to inspect what it detected, then write the files:

```bash
# Preview detected stack, scripts, and workflow YAML
python3 <skill-dir>/scripts/generate-ci.py "<project-dir>" --dry-run

# Write .github/workflows/ci.yml + portable scripts/selcy/ copies (+ optional CODEOWNERS)
python3 <skill-dir>/scripts/generate-ci.py "<project-dir>" --codeowners "@<github-handle>"
```

What it writes:
- **`.github/workflows/ci.yml`** — triggers on `push` to `main` and `milestone/*`, and on `pull_request` targeting `main`. Runs only the lint/typecheck/test/build commands actually declared in the project's manifests, plus `verify-gate.py --mode bootstrap` (when `context/` exists) and `security-scan.py --fail-on high`.
- **`<project-dir>/scripts/selcy/verify-gate.py` & `<project-dir>/scripts/selcy/security-scan.py`** — zero-dependency stdlib Python copies committed inside the project so GitHub Actions runners never depend on local agent skill directories.
- **`.github/CODEOWNERS`** (when `--codeowners` is passed) — requires owner review on `/context/` (specs & standards contracts), `/.github/workflows/`, and the repo root.

`generate-ci.py` refuses to overwrite an existing workflow or `CODEOWNERS` unless `--force` is passed explicitly.

## Recommended GitHub Branch Protection (Milestone → Main Flow)

After the first CI run turns green on GitHub, configure branch protection (or a GitHub Ruleset) on `main`:

1. **Require a pull request before merging** — matches SELCy's milestone integration-branch model (`milestone/<slug>` → PR → `main`).
2. **Require status checks to pass before merging** — select `Checks, security scan, and SELCy gates` (from `.github/workflows/ci.yml`).
3. **Require review from Code Owners** — when `.github/CODEOWNERS` is enabled, stops any PR from quietly rewriting `context/` contracts or relaxing CI checks.
4. **Block force pushes and branch deletions** on `main`.

For local-only repositories with no GitHub remote, skip `/selcy-deploy ci` (state `local-only` in one line) and run `verify-gate.py` + `security-scan.py` locally before tagging a milestone.
