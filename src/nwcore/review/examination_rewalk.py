"""The re-walk history of an examination: its per-iteration counts and its escalated count, or absent when none is recorded.

The history is written by slice X2. A record without it carries none, so the reader is absent and every count that has no
source prints as not measured. The first iteration has no earlier iteration to re-walk, so its re-walk counts are zero by
definition.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.review.iteration_rewalk import IterationRewalk


if TYPE_CHECKING:
    from collections.abc import Mapping


NOT_MEASURED = "not measured"


@dataclass(frozen=True)
class ExaminationRewalk:
    """The per-iteration history in order (index 0 is the first iteration), or None; the escalated count, or None."""

    iterations: tuple[IterationRewalk, ...] | None
    escalated: int | None

    @classmethod
    def absent(cls) -> ExaminationRewalk:
        return cls(iterations=None, escalated=None)

    @classmethod
    def of(cls, payload: Mapping) -> ExaminationRewalk:
        """The history the published outside items carry under `rewalk`; absent when they carry none."""
        raw = payload.get("rewalk")
        if raw is None:
            return cls.absent()
        return cls(
            iterations=tuple(
                IterationRewalk(
                    re_walked=row["re_walked"],
                    kept=row["kept"],
                    broke_passed=row["broke_passed"],
                )
                for row in raw["iterations"]
            ),
            escalated=raw["escalated"],
        )

    def words(self, iteration: int) -> str:
        """The re-walk and escalation words of the examination line for the iteration (1 is the first)."""
        if iteration == 1:
            walk = IterationRewalk(re_walked=0, kept=0, broke_passed=0)
        elif self.iterations is not None and len(self.iterations) >= iteration:
            walk = self.iterations[iteration - 1]
        else:
            walk = None
        if walk is None:
            counts = (
                f"re-walked {NOT_MEASURED}, kept {NOT_MEASURED}, "
                f"broke a passed row {NOT_MEASURED}"
            )
        else:
            counts = (
                f"re-walked {walk.re_walked}, kept {walk.kept}, "
                f"broke a passed row {walk.broke_passed}"
            )
        escalated = NOT_MEASURED if self.escalated is None else str(self.escalated)
        return f"{counts}, escalated {escalated}"
