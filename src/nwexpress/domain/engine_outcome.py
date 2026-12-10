"""The value of an nwcore outcome, or the nwexpress Refusal of its defects, which the command adapter reports.

A single defect is raised with its WHAT, WHY and HOW unchanged. Several independent defects are raised as one refusal that
numbers the WHAT, WHY and HOW of each defect in order, so the person sees every defect in one pass.
"""

from __future__ import annotations

from typing import TypeVar

from nwcore.result.outcome import Built, Refused
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


T = TypeVar("T")


def unwrap(outcome: Built[T] | Refused, refusal_id: RefusalId) -> T:
    """The built value; a refused outcome is raised with its defects' WHAT, WHY and HOW."""
    if isinstance(outcome, Refused):
        defects = outcome.refusal.defects
        if len(defects) == 1:
            first = defects[0]
            raise Refusal(
                refusal_id=refusal_id,
                what=first.what,
                why=first.why,
                how=first.how or None,
                remedy=first.remedy,
            )
        raise Refusal(
            refusal_id=refusal_id,
            what=f"{len(defects)} defects in the schema: {_numbered(d.what for d in defects)}",
            why=_numbered(d.why for d in defects),
            how=_numbered(d.how for d in defects),
        )
    return outcome.value


def _numbered(texts) -> str:
    return " ".join(f"({index}) {text}" for index, text in enumerate(texts, start=1))
