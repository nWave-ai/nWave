"""What the commit-hook check of a work tree did: its outcome, the hook directory it read, whether other worktrees share it,
and the names it changed. The check is decided by nwcore.domain.lane.hook_state; this value carries its result out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.lane.hook_outcome import HookOutcome


@dataclass(frozen=True)
class HookReport:
    outcome: HookOutcome
    hooks_dir: Path | None = None
    shared: bool = False
    changed: tuple[str, ...] = ()
