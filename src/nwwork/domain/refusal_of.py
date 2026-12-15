"""A refusal built from the defects a decision has already found, with no value to return.

The defects are never empty: a decision that found none builds its value instead, so an empty list is
a programming error and raises.
"""

from collections.abc import Iterable

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused


def refusal_of(defects: Iterable[Defect]) -> Refused:
    result = checked(None, tuple(defects))
    if isinstance(result, Refused):
        return result
    raise ValueError("a refusal needs at least one defect")
