"""The numeric kind: a named standard function's result compared with its limits under an absolute tolerance.

Relations: at_least (the shortfall below the limit is at most the tolerance), at_most (the excess above the limit is at
most the tolerance), equal (the distance from the limit is at most the tolerance) and between (both ends widened by the
tolerance). A non-finite result matches no relation and is refused. Binary floating point is the comparison arithmetic.

Every construction path runs the same validator: build returns its refusal as a Finding for caller input, and direct
construction raises ValueError, because a spec built by hand with an unregistered function is a programming error.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.checks.standard_functions.registry import lookup, registered_names
from nwcore.checks.standard_functions.standard_function import (
    INTEGER_BOUND,
    StandardFunction,
)


RELATIONS = ("at_least", "at_most", "equal", "between")


@dataclass(frozen=True)
class NumericSpec:
    function: StandardFunction
    args: tuple
    relation: str
    limits: tuple
    tolerance: float

    def __post_init__(self) -> None:
        refused = _refusal(
            self.function, self.args, self.relation, self.limits, self.tolerance
        )
        if refused is not None:
            raise ValueError(f"{refused.subject}: {refused.details}")
        object.__setattr__(self, "tolerance", float(self.tolerance))

    @classmethod
    @total_entry("numeric", "NumericSpec.build")
    def build(
        cls,
        name: object,
        args: object,
        relation: object,
        limits: object,
        tolerance: object,
    ) -> NumericSpec | Finding:
        function = lookup(name)
        if isinstance(function, Finding):
            return function
        refused = _refusal(function, args, relation, limits, tolerance)
        if refused is not None:
            return refused
        return cls(function, args, relation, limits, float(tolerance))


@total_entry("numeric", "decide_numeric")
def decide_numeric(spec: NumericSpec) -> Decision | Finding:
    if type(spec) is not NumericSpec:
        return Finding("numeric", "spec", "not a numeric spec")
    result = spec.function.run(*spec.args)
    if isinstance(result, Finding):
        return result
    if type(result) is float and not math.isfinite(result):
        return Finding("numeric", spec.function.name, "result is not finite")
    if _holds(spec.relation, spec.limits, spec.tolerance, result):
        return Decision(result)
    return Finding(
        "numeric",
        spec.function.name,
        f"{diagnostic_subject(result)} is outside {spec.relation} {diagnostic_subject(spec.limits)}",
    )


def _is_registered(function: object) -> bool:
    return type(function) is StandardFunction and lookup(function.name) is function


def _refusal(
    function: object, args: object, relation: object, limits: object, tolerance: object
) -> Finding | None:
    if not _is_registered(function):
        subject = function.name if type(function) is StandardFunction else function
        return Finding(
            "standard_function",
            diagnostic_subject(subject),
            "not registered: " + ", ".join(registered_names()),
        )
    refused = function.accepts(args)
    if refused is not None:
        return refused
    if type(relation) is not str or relation not in RELATIONS:
        return Finding(
            "numeric", diagnostic_subject(relation), "relation: " + ", ".join(RELATIONS)
        )
    if not _limits_fit(relation, limits):
        return Finding("numeric", diagnostic_subject(relation), "limits do not fit")
    if not _number_fits(tolerance) or tolerance < 0:
        return Finding("numeric", "tolerance", "not a finite count")
    return None


def _holds(relation: str, limits: tuple, tolerance: float, value: float) -> bool:
    if relation == "at_least":
        return limits[0] - value <= tolerance
    if relation == "at_most":
        return value - limits[0] <= tolerance
    if relation == "equal":
        return abs(value - limits[0]) <= tolerance
    low, high = limits
    return low - value <= tolerance and value - high <= tolerance


def _limits_fit(relation: str, limits: object) -> bool:
    if type(limits) is not tuple or not all(_number_fits(limit) for limit in limits):
        return False
    if relation == "between":
        return len(limits) == 2 and limits[0] <= limits[1]
    return len(limits) == 1


def _number_fits(value: object) -> bool:
    if type(value) is int:
        return abs(value) <= INTEGER_BOUND
    return type(value) is float and math.isfinite(value)
