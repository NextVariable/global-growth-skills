#!/usr/bin/env python3
"""Validate the five-Skill catalog and offline installer behavior."""

from pathlib import Path
import re
import subprocess
import sys
from install import load_catalog, validate_install_record

ROOT = Path(__file__).resolve().parents[1]


def documentation_errors(root):
    """Check maintained documentation links; raw historical outputs are not rewritten."""
    errors = []
    files = [root / "README.md", root / "CONTRIBUTING.md"]
    files += list((root / "docs").rglob("*.md"))
    files += list((root / "examples").rglob("*.md"))
    files += list((root / "skills").rglob("*.md"))
    files += [root / "THIRD_PARTY_NOTICES.md"]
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
    try:
        entries = load_catalog()
        validate_install_record(entries, ROOT / "validation/accepted-install.json")
    except (OSError, ValueError, KeyError) as exc:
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
