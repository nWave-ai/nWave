"""The shape a review round reads: the candidate a review judged and the outcome its record gives it.

Any value with these two attributes is an entry: the nwexpress verdicts and the nwdes review records both are, so the
round count needs no type from either tool.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Hashable


class ReviewEntry(Protocol):
    candidate: Hashable
    outcome: str
