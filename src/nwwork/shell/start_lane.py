"""The one effect of a start: create the missing folders of the lane path, add the worktree, and undo
exactly the folders this call created when the folders or git refuse.

Start writes no record, so it takes no store lock; git refuses a second worktree on the same branch or
path, and the decision already refused a lane that is open or a folder that is taken.
"""

from pathlib import Path

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwwork.domain.start_plan import StartPlan
from nwwork.shell import git


def _missing_ancestors(target: Path) -> list[Path]:
    missing: list[Path] = []
    cursor = target.parent
    while not cursor.exists():
        missing.append(cursor)
        cursor = cursor.parent
    return list(reversed(missing))


def _undo(created: list[Path]) -> None:
    for folder in reversed(created):
        try:
            folder.rmdir()
        except OSError:
            return


def open_lane(root: Path, plan: StartPlan) -> Built[Path] | Refused:
    target = root / plan.location.path
    created: list[Path] = []
    for folder in _missing_ancestors(target):
        try:
            folder.mkdir()
        except OSError as error:
            _undo(created)
            return refuse(
                f"LaneFolderNotCreated: {folder}",
                f"The folder of the lane could not be created: {error}.",
                "Make the parent folder writable, then run nwwork start again; nothing was left behind.",
            )
        created.append(folder)
    result = git.add_worktree(root, plan.location.branch, target, plan.trunk_tip)
    if isinstance(result, Refused):
        _undo(created)
        return result
    return Built(target)
