"""The refusals an expected failure of a write step builds, from the values the step was given.

A step returns one of these builders, as a Failure, when it fails in a way it names. The envelope of open_lane calls it only
after the rollback, so nothing here runs before what was attempted is undone. The words of each refusal are the flavour's:
these carry the kind and the facts, and the clone words them.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.records import safe_text
from nwcore.lane.open.refusal_kind import RefusalKind


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.lane.git_hooks_error import GitHooksError


# A failure a step names: called once, after the rollback, to build the refusal of what could not be done.
Failure = Callable[[], LaneRefused]


def folder_uncreatable(folder: Path, error: OSError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.FOLDER_UNCREATABLE,
        (("folder", folder), ("error", safe_text(error))),
    )


def folder_inside_repository(folder: Path, enclosing: Path) -> LaneRefused:
    return LaneRefused(
        RefusalKind.FOLDER_INSIDE_REPOSITORY,
        (("folder", folder), ("enclosing", enclosing)),
    )


def worktree_failed(
    dest: Path, branch: str, base: str | None, error: GitHooksError
) -> LaneRefused:
    return LaneRefused(
        RefusalKind.WORKTREE_ADD_FAILED,
        (
            ("dest", dest),
            ("branch", branch),
            ("base", base),
            ("error", safe_text(error)),
        ),
    )


def install_unwritable(checkout: Path, error: OSError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.INSTALL_UNWRITABLE,
        (("main", checkout), ("error", safe_text(error))),
    )


def exclude_unwritable(checkout: Path, error: object) -> LaneRefused:
    return LaneRefused(
        RefusalKind.EXCLUDE_UNWRITABLE,
        (("main", checkout), ("error", safe_text(error))),
    )


def guard_place_unreadable(checkout: Path, error: GitHooksError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.GUARD_PLACE_UNREADABLE,
        (("main", checkout), ("error", safe_text(error))),
    )


def guard_foreign(target: Path, checkout: Path) -> LaneRefused:
    return LaneRefused(
        RefusalKind.GUARD_FOREIGN, (("target", target), ("main", checkout))
    )


def guard_unwritable(checkout: Path, error: OSError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.GUARD_UNWRITABLE,
        (("main", checkout), ("error", safe_text(error))),
    )
