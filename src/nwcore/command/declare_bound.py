"""The declared time bound of a command: the seconds it may run, when they are a whole number from one up to the ceiling.

The ceiling is the caller's: the bound does not decide it. A declared value that is a boolean, not an integer or below one
is refused as not a whole number; one above the ceiling is refused as above it. Both are returned, never raised.
"""

from __future__ import annotations

from nwcore.command.bound_problem import BoundProblem
from nwcore.command.bound_refusal import BoundRefusal


def declare_bound(seconds: object, ceiling: int) -> int | BoundRefusal:
    if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds < 1:
        return BoundRefusal(BoundProblem.NOT_A_WHOLE_NUMBER, seconds)
    if seconds > ceiling:
        return BoundRefusal(BoundProblem.ABOVE_CEILING, seconds)
    return seconds
