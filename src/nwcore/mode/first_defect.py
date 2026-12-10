"""The first defect of an ordered list of checks: each check gives a legacy message when it names a defect, else None.

The checks are pure and cannot fail, so they may all be evaluated; the first message in order is the one refused.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable


def defect_when(condition: bool, message: str) -> str | None:
    return message if condition else None


def first_defect(messages: Iterable[str | None]) -> str | None:
    return next((message for message in messages if message is not None), None)
