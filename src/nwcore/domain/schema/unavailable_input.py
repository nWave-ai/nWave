"""A value whose producer failed: the defect that explains why no value exists."""

from dataclasses import dataclass

from nwcore.result.defect import Defect


@dataclass(frozen=True)
class UnavailableInput:
    """A failed producer, not an absent or malformed downstream value."""

    defect: Defect
