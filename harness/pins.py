"""Prepare the same fixed Git objects the standalone installer uses."""

from pathlib import Path
import subprocess

from scripts.install import fetch

from .codex_host import skill_documents
from .contracts import HarnessError, ROOT
from .registry import ROLES, skill_registry


def stage_checkouts(directory):
    """Accept a full clone, prepared snapshot or legacy stage directories."""
    root = Path(directory)
    shared = root if (root / ".git").exists() else root / "shared"
    if (shared / ".git").exists():
        return dict.fromkeys(ROLES, shared)
    return {stage: root / stage for stage in ROLES}


def prepare_pins(directory):
    root = Path(directory).resolve()
    if root.is_relative_to(ROOT) or any((p / ".git").exists() for p in (root, *root.parents)):
        raise HarnessError("use a new Skill checkout directory outside Git")
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    pins = skill_registry()
    checkout = root / "shared"
    try:
        fetch(next(iter(pins.values())), checkout)
        for pin in pins.values():
            skill_documents(checkout, pin)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise HarnessError("could not prepare the shared Skill snapshot; check network and retry") from exc
    return {"status": "prepared", "stages": list(pins)}
