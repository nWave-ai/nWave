"""The size line of the review packet: the size of a candidate that is a commit, counted from the recorded base commit to
the candidate with the existing change reader. A candidate that is not a commit, or a change that cannot be read, has no
size, and the line says so with the reason.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.identity.identity import Commit, parse_identity
from nwcore.result.outcome import Built
from nwexpress.domain.change_size import ChangeSize
from nwexpress.infrastructure.baseline_store import change_of


if TYPE_CHECKING:
    from nwexpress.domain.baseline import Baseline

NOT_MEASURED = "size: not measured"


def size_line(candidate: str, baseline: Baseline) -> str:
    """The size line for the candidate identity the packet names: "commit:<hash>" or "tree:<digest>"."""
    identity = parse_identity(candidate)
    if not (isinstance(identity, Built) and isinstance(identity.value, Commit)):
        return (
            f"{NOT_MEASURED}: {candidate} is not a commit, and only a commit has a change from the base to count; "
            "commit the changes and run packet again"
        )
    if not baseline.is_available:
        return f"{NOT_MEASURED}: {baseline.reason}"
    try:
        counts = change_of(baseline, working=False).line_counts()
    except GitDiffError as error:
        return f"{NOT_MEASURED}: {error}"
    return ChangeSize.of(counts).line()
