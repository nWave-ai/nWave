"""The values the generic verbs of the engine read from outside, as plain frozen data.

The composition root reads each value through an adapter and passes it in; the engine never reads a file, a store, the
environment or a clock. A value carries facts only, never history.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewState:
    """The review log read as a value: the recorded steps the rework desk reopened, which the handoff marks stale."""

    reopened: frozenset[str]
