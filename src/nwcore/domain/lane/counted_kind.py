from enum import Enum


class CountedKind(Enum):
    """The five kinds of counted lane, each named as the refusal lists it."""

    ON_BRANCH = "worktree on branch"
    DETACHED = "detached worktree"
    LOCKED = "locked worktree"
    PRUNABLE = "prunable worktree"
    BRANCH = "branch without worktree"
