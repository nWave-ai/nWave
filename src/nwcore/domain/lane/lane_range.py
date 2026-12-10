"""The commits of the lane, oldest first, and why the trunk is unknown (None when the range excludes the trunk)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LaneRange:
    commits: tuple[str, ...]
    unknown_trunk: str | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "commits", tuple(self.commits))
