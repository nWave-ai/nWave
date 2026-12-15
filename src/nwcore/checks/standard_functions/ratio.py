"""The ratio standard function: a part divided by a whole. A zero whole has no defined ratio, and an integer beyond the
integer bound is refused, so the division cannot overflow a float on any direct call."""

from __future__ import annotations

from nwcore.checks.finding import Finding
from nwcore.checks.standard_functions.standard_function import integer_fits


def ratio(part: int, whole: int) -> float | Finding:
    if not (integer_fits(part) and integer_fits(whole)):
        return Finding("standard_function", "ratio", "integer over 2 to the 53")
    if whole == 0:
        return Finding("standard_function", "ratio", "whole is zero")
    return part / whole
