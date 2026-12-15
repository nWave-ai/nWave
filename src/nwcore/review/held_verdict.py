"""One verdict: the candidate it judged, the outcome and the reviewer who gave it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity
    from nwcore.review.outcome import Outcome
    from nwcore.review.reviewer import Reviewer


@dataclass(frozen=True)
class HeldVerdict:
    candidate: Identity
    outcome: Outcome
    reviewer: Reviewer
