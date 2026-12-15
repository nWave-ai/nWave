"""The days_between standard function: the days from a start date to as_of, both ISO dates written YYYY-MM-DD.

The caller gives today's date as as_of; the function reads no clock. The day count is civil-calendar arithmetic on the two
dates, so a text that is not a real date is refused with a Finding.
"""

from __future__ import annotations

from nwcore.checks.finding import Finding


DIGITS = "0123456789"
FIELD_WIDTHS = (4, 2, 2)
MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def days_between(start: str, as_of: str) -> int | Finding:
    first = _ordinal(start)
    last = _ordinal(as_of)
    if first is None or last is None:
        return Finding("standard_function", "days_between", "not an ISO date")
    return last - first


def _ordinal(text: str) -> int | None:
    parts = text.split("-")
    if len(parts) != 3 or not all(
        _digits(part, width) for part, width in zip(parts, FIELD_WIDTHS, strict=True)
    ):
        return None
    year, month, day = (int(part) for part in parts)
    if year < 1 or not 1 <= month <= 12 or not 1 <= day <= _days_in_month(year, month):
        return None
    years = year - int(month <= 2)
    era = years // 400
    year_of_era = years - era * 400
    shifted_month = (month + 9) % 12
    day_of_year = (153 * shifted_month + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era


def _digits(part: str, width: int) -> bool:
    return len(part) == width and all(character in DIGITS for character in part)


def _days_in_month(year: int, month: int) -> int:
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if month == 2 and leap:
        return 29
    return MONTH_DAYS[month - 1]
