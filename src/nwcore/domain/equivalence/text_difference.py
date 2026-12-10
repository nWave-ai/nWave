"""The first character at which two texts differ, located by line and column and quoted on both sides."""

from __future__ import annotations

from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.finding import Finding


def text_difference(
    field: str, left: str, right: str, left_label: str, right_label: str
) -> Difference | None:
    if left == right:
        return None
    index = next(
        (
            position
            for position, pair in enumerate(zip(left, right, strict=False))
            if pair[0] != pair[1]
        ),
        min(len(left), len(right)),
    )
    line = left.count("\n", 0, index) + 1
    column = index - (left.rfind("\n", 0, index) + 1) + 1
    return Difference(
        field,
        Finding(
            what=(
                f"{field} differs at line {line}, column {column}: {right_label} has "
                f"{_line_at(right, line)!r}, {left_label} has {_line_at(left, line)!r}"
            ),
            why="the observed text is the behaviour, and one byte of difference is a difference",
            how=f"make {right_label} write what {left_label} writes at that line, or re-record the golden if the change is intended",
        ),
    )


def _line_at(text: str, number: int) -> str:
    lines = text.split("\n")
    return lines[number - 1] if number <= len(lines) else "<end of text>"
