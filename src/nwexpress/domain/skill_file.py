"""The file a skill is read from: SKILL.md in the directory the skill name names, under the skills root."""

from __future__ import annotations

from pathlib import Path


SKILL_FILE = "SKILL.md"


def skill_file(root: Path, name: object) -> Path:
    """The SKILL.md of the named skill directory under the root; the name is the directory, never a path."""
    return root / str(name) / SKILL_FILE
