"""The time of an approval: an ISO 8601 time in UTC, in whole seconds, such as 2026-12-12T09:00:00+00:00.

One fixed form, so two stamps compare as text and a lock written on one machine reads on another. The clock hands the add a
text; approval_time_of decides whether it is a stamp, and the lock reader does the same for a stamp it finds in a file. The
decision reads the text only: the domain imports no clock module, so the calendar rules are written here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_FORM = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\+00:00",
)
_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_LAST_HOUR = 23
_LAST_MINUTE_OR_SECOND = 59


def _is_leap_year(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _is_approval_time(text: str) -> bool:
    found = _FORM.fullmatch(text)
    if found is None:
        return False
    year, month, day, hour, minute, second = (int(part) for part in found.groups())
    if not 1 <= month <= len(_DAYS_IN_MONTH) or year == 0:
        return False
    days = _DAYS_IN_MONTH[month - 1] + (1 if month == 2 and _is_leap_year(year) else 0)
    return (
        1 <= day <= days
        and hour <= _LAST_HOUR
        and minute <= _LAST_MINUTE_OR_SECOND
        and second <= _LAST_MINUTE_OR_SECOND
    )


@dataclass(frozen=True)
class ApprovalTime:
    value: str

    def __post_init__(self) -> None:
        if not _is_approval_time(self.value):
            raise ValueError(f"not an approval time: {self.value!r}")


def approval_time_of(text: str) -> ApprovalTime | None:
    return ApprovalTime(text) if _is_approval_time(text) else None
