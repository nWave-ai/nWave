"""The candidate of an integration: the trunk tip the lane expects and the commit that is merged."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    expected: str
    tip: str
