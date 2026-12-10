"""A named standard function: its parameter kinds, the function, and the check that a tuple of arguments fits them.

Integer arguments are bounded to plus or minus 2 to the 53, so a float conversion inside a standard function or a
comparison in a numeric kind is exact and cannot overflow. A standard function also refuses such an integer itself
when called directly, so the bound holds on every path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry


if TYPE_CHECKING:
    from collections.abc import Callable


INTEGER_BOUND = 2**53


def integer_fits(value: object) -> bool:
    return type(value) is int and abs(value) <= INTEGER_BOUND


@dataclass(frozen=True)
class StandardFunction:
    name: str
    parameters: tuple[str, ...]
    run: Callable[..., int | float | Finding]

    @total_entry("standard_function", "accepts")
    def accepts(self, args: object) -> Finding | None:
        if type(args) is not tuple or len(args) != len(self.parameters):
            return Finding(
                "standard_function",
                self.name,
                f"takes {len(self.parameters)} arguments",
            )
        for kind, arg in zip(self.parameters, args, strict=True):
            if not _fits(kind, arg):
                return Finding(
                    "standard_function",
                    self.name,
                    f"{kind} expected, got {diagnostic_subject(type(arg))}",
                )
        return None


def _fits(kind: str, arg: object) -> bool:
    if kind == "text":
        return type(arg) is str
    if kind == "int":
        return integer_fits(arg)
    return integer_fits(arg) or type(arg) is float
