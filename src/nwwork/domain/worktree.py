"""A registered git worktree, as the shell reads it: its folder, its branch and whether it is usable.

branch is the full ref name git lists (refs/heads/...), or None for a detached worktree. prunable is
true when git marks the registration as stale or when its folder no longer exists. age_hours is the
time since the worktree was created, read by the shell, or None when it is not known.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Worktree:
    path: str
    branch: str | None
    prunable: bool = False
    age_hours: float | None = None
