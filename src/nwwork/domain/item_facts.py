"""The facts of one feature the projection shows beside its state. Every value is read, never stored.

commit and released_tag are None in this slice: no reader of those facts exists yet.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ItemFacts:
    worktree: str | None
    worktree_age_h: float | None
    commit: str | None = None
    released_tag: str | None = None
