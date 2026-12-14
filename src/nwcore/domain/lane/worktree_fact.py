from dataclasses import dataclass


@dataclass(frozen=True)
class WorktreeFact:
    """One worktree of the project, as the adapter read it. label is its folder relative to the main checkout; branch is the
    branch it holds, or None when detached; holds is whether that branch holds commits the trunk does not, or None when there
    is no branch."""

    main: bool
    label: str
    branch: str | None
    locked: bool
    prunable: bool
    holds: bool | None
