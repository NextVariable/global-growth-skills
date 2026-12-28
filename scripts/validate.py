#!/usr/bin/env python3
"""Validate the five-Skill catalog and offline installer behavior."""

from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def verify_pinned_skills(root, revision):
    """Check the actual Git source used by the installer, independent of the manifest."""
    # An unpacked archive may itself be inside an unrelated Git project.
    if not (root / ".git").exists():
        return "SKIP: no Git checkout at the package root"

    def git(*args):
        return subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), *args],
            capture_output=True, text=True, timeout=15, check=True,
        ).stdout.strip()

    if git("rev-parse", "--show-prefix"):
        raise ValueError("Git selected a worktree outside the package root")
    if git("rev-parse", "--is-shallow-repository") == "true":
        return "SKIP: shallow checkout, use a full clone to verify the pinned commit"
    try:
        if git("cat-file", "-t", revision) != "commit":
            raise ValueError("catalog revision must be a commit")
    except subprocess.CalledProcessError as exc:
        raise ValueError("catalog commit is missing from the full checkout") from exc
    try:
        git("merge-base", "--is-ancestor", revision, "HEAD")
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            raise ValueError("catalog commit is not an ancestor of HEAD") from exc
        raise
    pinned = git("rev-parse", "--verify", f"{revision}:skills")
    if pinned != git("rev-parse", "--verify", "HEAD:skills"):
        raise ValueError("pinned skills/ differs from HEAD, update the catalog and installation record")
    return f"OK: skills/ matches catalog commit {revision[:12]}"


def documentation_errors(root):
    """Check local links, including release notes and archived validation records."""
    errors = []
    files = list(root.glob("*.md"))
    files += list((root / "validation").rglob("*.md"))
    files += list((root / "docs").rglob("*.md"))
    files += list((root / "examples").rglob("*.md"))
    files += list((root / "skills").rglob("*.md"))
    for path in files:
        if not path.is_file():
            continue
        body = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
        for link in re.findall(r"\[[^\]\n]+\]\(([^)]+)\)", body):
            target = link.split("#", 1)[0].strip("<>")
            if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                continue
            resolved = (path.parent / target).resolve()
            relative = path.relative_to(root)
            scope = root / relative.parts[0] / relative.parts[1] if relative.parts[0] == "skills" else root
            if not resolved.is_relative_to(scope.resolve()) or not resolved.exists():
                errors.append(f"broken documentation link: {path.relative_to(root)} -> {target}")
    return errors


if __name__ == "__main__":
    from install import load_catalog, validate_install_record

    try:
        entries = load_catalog()
        validate_install_record(entries, ROOT / "validation/accepted-install.json")
        print("Pinned source:", verify_pinned_skills(ROOT, entries[0]["revision"]))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Catalog failed: {exc}")
        sys.exit(1)
    errors = documentation_errors(ROOT)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print(f"Catalog: {len(entries)} independent Skills in one repository")
    sys.exit(
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT
        ).returncode
    )
