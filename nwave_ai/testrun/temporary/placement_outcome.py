"""The outcome of placing a test run's temporary folder: placed on RAM, or a fallback to disk with the reason, one file, sum type."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Placed:
    """The RAM folder the run's temporary files go to."""

    folder: str


@dataclass(frozen=True)
class FellBack:
    """The run cannot use RAM; the reason names what is missing, with the numbers it was judged by."""

    reason: str


PlacementOutcome = Placed | FellBack
