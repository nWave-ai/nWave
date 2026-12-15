"""The remedy of a refusal that belongs to the api = 1 form only.

Only the api form's own reads attach a remedy. A legacy refusal carries none, so its wording and its HOW stay as they were.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, TypeVar

from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


T = TypeVar("T")


def with_api_remedy(
    outcome: Built[T] | Refused, where: str, key: str, expected: str
) -> Built[T] | Refused:
    """The same outcome; a refusal's first defect names where the fix goes, which key, and the value it must have."""
    if not isinstance(outcome, Refused):
        return outcome
    from nwcore.result.remedy import Remedy  # loaded only when a remedy is attached

    first: Defect = outcome.refusal.first
    remedy = Remedy(where, key, expected)
    return Refused(Refusal(replace(first, remedy=remedy), outcome.refusal.rest))
