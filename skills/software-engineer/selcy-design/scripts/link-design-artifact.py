#!/usr/bin/env python3
"""Link an Open Design HTML artifact into design/ and optionally capture a PNG screenshot.

Resolves the physical artifact file inside the Open Design project directory,
creates a portable relative symlink at `design/<link-name>` (falling back to an
absolute symlink across Windows drives, or a recorded file copy when Windows
symlink privileges are unavailable), and optionally renders a headless Chromium
PNG screenshot without hardcoding a Playwright browser revision.

Usage:
    python3 scripts/link-design-artifact.py \
        --project-dir <selcy-project-dir> \
        --artifact <artifact-path-from-get_run> \
        --link-name <NN-slug-ref.html> \
        [--resolved-dir <resolvedDir-from-get_project>] \
        [--project-id <od-project-id>] \
        [--od-data-dir <od-data-dir>] \
        [--screenshot <design/NN-slug.png>] \
        [--screenshot-only] \
        [--width 1360] [--height 900]
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import pathlib
import shutil
import subprocess
import sys


def resolve_artifact(
    artifact: str,
    resolved_dir: str | None,
    project_id: str | None,
    od_data_dir: str | None,
    project_dir: pathlib.Path | None = None,
) -> pathlib.Path:
    candidates: list[pathlib.Path] = []
    art_path = pathlib.Path(artifact)
    if art_path.is_absolute():
        candidates.append(art_path)
    if resolved_dir:
        candidates.append(pathlib.Path(resolved_dir) / artifact)

    data_roots: list[pathlib.Path] = []
    for raw in (
        od_data_dir,
        os.environ.get("OD_DATA_DIR"),
        os.path.expanduser("~/open-design/.od"),
    ):
        if raw:
            p = pathlib.Path(raw)
            if p not in data_roots:
                data_roots.append(p)

    for root in data_roots:
        if project_id:
            candidates.append(root / "projects" / project_id / artifact)
        candidates.append(root / artifact)

    if project_dir is not None:
        candidates.append(project_dir / "design" / artifact)
        candidates.append(project_dir / artifact)

    for cand in candidates:
        if cand.is_file():
            return cand.resolve()

    checked = ", ".join(str(c) for c in candidates) or "(no candidate directories)"
    raise FileNotFoundError(
        f"Open Design artifact '{artifact}' not found. Checked: {checked}. "
        "Pass --resolved-dir from get_project(project) and --artifact from get_run.artifactPaths "
        "(or an in-repo design/<file>-ref.html path with --screenshot-only)."
    )


def find_git_toplevel(project_dir: pathlib.Path) -> pathlib.Path | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(project_dir), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return pathlib.Path(proc.stdout.strip()).resolve()
    except OSError:
        pass
    return None


def find_headless_chromium() -> str | None:
    env_bin = os.environ.get("CHROMIUM_BIN")
    if env_bin and pathlib.Path(env_bin).is_file():
        return env_bin

    patterns = [
        os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"),
        os.path.expanduser(
            "~/Library/Caches/ms-playwright/chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"
        ),
    ]
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        patterns.append(
            os.path.join(local_app, "ms-playwright", "chromium-*", "chrome-win*", "chrome.exe")
        )

    matches: list[str] = []
    for pat in patterns:
        matches.extend(glob.glob(pat))
    if matches:
        # Sort by revision number descending so the newest installed Playwright Chromium wins.
        def rev_key(p: str) -> int:
            for part in pathlib.Path(p).parts:
                if part.startswith("chromium-") and part[9:].isdigit():
                    return int(part[9:])
            return 0

        matches.sort(key=rev_key, reverse=True)
        return matches[0]

    for binary in ("chromium", "chromium-browser", "headless-shell", "google-chrome", "chrome", "msedge"):
        found = shutil.which(binary)
        if found:
            return found
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True)
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--link-name", help="Target filename under design/ (required unless --screenshot-only)")
    parser.add_argument("--resolved-dir")
    parser.add_argument("--project-id")
    parser.add_argument("--od-data-dir")
    parser.add_argument("--screenshot")
    parser.add_argument(
        "--screenshot-only",
        action="store_true",
        help="Capture PNG screenshot from an existing HTML file without creating or modifying symlinks (for static-html-fallback or multi-breakpoint captures).",
    )
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Always materialize design/<link-name> as an in-repo file copy instead of a symlink.",
    )
    parser.add_argument(
        "--symlink",
        action="store_true",
        help="Force symlink creation even when the source artifact lies outside the Git repository.",
    )
    parser.add_argument("--width", type=int, default=1360)
    parser.add_argument("--height", type=int, default=900)
    args = parser.parse_args()

    if not args.screenshot_only and not args.link_name:
        print("ERROR: --link-name is required unless --screenshot-only is set.", file=sys.stderr)
        return 2
    if args.screenshot_only and not args.screenshot:
        print("ERROR: --screenshot is required when --screenshot-only is set.", file=sys.stderr)
        return 2

    project_dir = pathlib.Path(args.project_dir).resolve()
    try:
        resolved = resolve_artifact(
            args.artifact,
            args.resolved_dir,
            args.project_id,
            args.od_data_dir,
            project_dir=project_dir,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    warning: str | None = None
    link_path: pathlib.Path | None = None
    target: str | None = None

    if args.screenshot_only:
        link_path = resolved
        target = str(resolved)
        link_mode = "screenshot_only"
    else:
        link_path = project_dir / "design" / args.link_name
        link_path.parent.mkdir(parents=True, exist_ok=True)
        # Guard against self-unlink when source artifact already lives at design/<link-name>
        # (common in static-html-fallback mode).
        same_target = False
        if link_path.exists() and not link_path.is_symlink():
            try:
                same_target = resolved.samefile(link_path)
            except OSError:
                same_target = resolved == link_path.resolve()

        if same_target:
            target = link_path.name
            link_mode = "in_place_existing"
        else:
            if link_path.is_symlink() or link_path.exists():
                link_path.unlink()

            git_root = find_git_toplevel(project_dir)
            outside_git_repo = False
            if git_root is not None:
                try:
                    resolved.relative_to(git_root)
                except ValueError:
                    outside_git_repo = True

            if args.copy or (outside_git_repo and not args.symlink):
                shutil.copy2(resolved, link_path)
                target = str(resolved)
                link_mode = "copied_external_git_safe"
            else:
                try:
                    target = os.path.relpath(resolved, link_path.parent)
                    link_mode = "relative_symlink"
                except ValueError:
                    target = str(resolved)
                    link_mode = "absolute_symlink_cross_drive"

                try:
                    os.symlink(target, link_path)
                except OSError as exc:
                    # Windows without Developer Mode / admin rights cannot create symlinks; copy and warn.
                    shutil.copy2(resolved, link_path)
                    link_mode = "copied_fallback"
                    warning = (
                        f"Symlink creation failed ({exc}); wrote a file copy instead. "
                        "Record this fallback exception in design/NN-<slug>.md."
                    )

                if link_mode == "absolute_symlink_cross_drive":
                    warning = (
                        "Cross-drive symlink used an absolute target; record this portability "
                        "exception in design/NN-<slug>.md."
                    )

    screenshot_out: str | None = None
    if args.screenshot:
        browser = find_headless_chromium()
        if not browser:
            print(
                "ERROR: no headless Chromium binary found (set CHROMIUM_BIN or install Playwright Chromium).",
                file=sys.stderr,
            )
            return 2
        png_path = pathlib.Path(args.screenshot)
        if not png_path.is_absolute():
            png_path = project_dir / png_path
        png_path.parent.mkdir(parents=True, exist_ok=True)
        file_url = resolved.as_uri()
        cmd = [
            browser,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={args.width},{args.height}",
            f"--screenshot={png_path}",
            file_url,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not png_path.is_file():
            print(
                f"ERROR: Chromium screenshot failed (exit {proc.returncode}): {proc.stderr.strip()}",
                file=sys.stderr,
            )
            return 3
        screenshot_out = str(png_path)

    if warning:
        print(f"WARNING: {warning}", file=sys.stderr)

    print(
        json.dumps(
            {
                "resolvedArtifact": str(resolved),
                "designLink": str(link_path),
                "target": target,
                "mode": link_mode,
                "screenshot": screenshot_out,
                "warning": warning,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
