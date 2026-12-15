"""Add the folder facts git does not list: a missing folder is prunable, and the age of a folder is read.

The age is the time since the worktree's .git file was written, which git does at creation and never
again. It is read once per command, against the same clock reading the projection uses.
"""

from dataclasses import replace
from pathlib import Path

from nwwork.domain.worktree import Worktree


def _age_hours(path: Path, now_seconds: float) -> float | None:
    try:
        written = (path / ".git").stat().st_mtime
    except OSError:
        return None
    return round(max(0.0, now_seconds - written) / 3600, 2)


def with_folder_facts(
    worktrees: tuple[Worktree, ...], now_seconds: float
) -> tuple[Worktree, ...]:
    facts = []
    for worktree in worktrees:
        folder = Path(worktree.path)
        present = folder.is_dir()
        facts.append(
            replace(
                worktree,
                prunable=worktree.prunable or not present,
                age_hours=_age_hours(folder, now_seconds) if present else None,
            )
        )
    return tuple(facts)
