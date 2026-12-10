"""The typed refusal value of one argument of a public function of the lane: the function, the parameter and the rejected type.

A function whose normal result is a value returns this refusal for a hostile argument; a function whose normal result is
None raises ArgumentRefusedError carrying it. It never holds the rejected value or its representation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ArgumentRefused:
    """function and parameter name the position; rejected is the type name of the value; expected names the kind."""

    function: str
    parameter: str
    rejected: str
    expected: str

    @property
    def message(self) -> str:
        return (
            f"WHAT: the argument {self.parameter} of {self.function} is refused: it is a value of type {self.rejected}, "
            f"not {self.expected}. "
            "WHY: the lane decides only on values of the declared type, and a value of another type can run its own "
            "methods before a decision; none of them is called. "
            f"HOW: pass {self.expected} as {self.parameter}."
        )

    def __str__(self) -> str:
        return self.message
