"""The result of a removal: the plugin taken out, the skill files deleted, the skill files kept because they changed since the install, and the files of an interrupted install that were left in place."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RemoveDone:
    name: str
    removed: tuple[str, ...]
    kept: tuple[str, ...]
    left: tuple[str, ...] = ()
