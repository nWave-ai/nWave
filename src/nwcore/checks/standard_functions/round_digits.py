"""The round_digits standard function: a value rounded to a count of digits, half to even as Python's round does."""

from __future__ import annotations

from nwcore.checks.finding import Finding


MAXIMUM_DIGITS = 15


def round_digits(value: float, digits: int) -> float | Finding:
    if not 0 <= digits <= MAXIMUM_DIGITS:
        return Finding("standard_function", "round_digits", "digits outside 0 to 15")
    return round(value, digits)
