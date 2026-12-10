"""The refusal of a replay batch at a stale step: the record it followed, the step it could not replay, the submission that
step was given, and the payload that step's record was refused with. The engine does not word it; the caller does."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.admission import Submission
    from nwcore.domain.journal.record import Record


@dataclass(frozen=True)
class ReplayRefused:
    after: Record | None
    step_id: str
    submission: Submission
    payload: object
