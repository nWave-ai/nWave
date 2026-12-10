"""What the facts say about a feature's lane: observed (with its worktree or none), or unobserved.

Unobserved means a git query failed. It never means "no lane": the state of such a feature is
withheld, not guessed.
"""

from dataclasses import dataclass

from nwwork.domain.worktree import Worktree


@dataclass(frozen=True)
class Observed:
    worktree: Worktree | None


@dataclass(frozen=True)
class Unobserved:
    reason: str


LaneObservation = Observed | Unobserved
