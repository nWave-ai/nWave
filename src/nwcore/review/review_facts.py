"""The current facts of one review call, derived by the caller from its store: no event, log or position.

The caller computes each field from the store as it is now. The decisions read these values only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity
    from nwcore.review.held_verdict import HeldVerdict


@dataclass(frozen=True)
class ReviewFacts:
    current: Identity
    frozen: Identity | None
    frozen_ever: frozenset[Identity]
    verdicted: frozenset[Identity]
    held: HeldVerdict | None
    latest_verdict: HeldVerdict | None
    open_finding_ids: tuple[str, ...]
