"""The tracked changes of a lane worktree: each path with an uncommitted tracked change is a defect of the given kind."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.problem import problem


@refused_by_value
def tracked_changes(status: tuple, kind: str) -> tuple:
    entries = exact(status, tuple, "tracked_changes", "status")
    label = exact_text(kind, "tracked_changes", "kind")
    return tuple(
        problem(
            label,
            path,
            "The worktree has an uncommitted tracked change.",
            "Commit or restore this path with git before retrying.",
        )
        for code, path in entries
        if code not in ("??", "!!")
    )
