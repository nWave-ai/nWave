"""Why a declared time bound is not usable: it is not a whole number of seconds from one up, or it is above the ceiling."""

from __future__ import annotations

from enum import StrEnum


class BoundProblem(StrEnum):
    NOT_A_WHOLE_NUMBER = "not_a_whole_number"
    ABOVE_CEILING = "above_ceiling"
