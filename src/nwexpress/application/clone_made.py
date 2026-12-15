"""A delivery worktree the lane open verb made: where it is, its branch, its base commit, its lane temporary folder, the report of
its commit hooks, and the warning lines the command prints on the error channel before it reports the lane."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.hook_report import HookReport


@dataclass(frozen=True)
class CloneMade:
    dest: Path
    branch: str
    commit: str
    folder: Path | None
    hooks: HookReport | None
    warnings: tuple[str, ...]
    authorized_by: str | None = None
