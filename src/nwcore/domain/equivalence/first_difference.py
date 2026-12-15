"""The first observable, in a fixed order, at which two masked observations disagree. Exit code, exception, standard output,
standard error, then the output tree."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.text_difference import text_difference
from nwcore.domain.equivalence.tree_difference import tree_difference


if TYPE_CHECKING:
    from nwcore.domain.equivalence.observation import Observation


def first_difference(
    left: Observation, right: Observation, left_label: str, right_label: str
) -> Difference | None:
    if left.exit_code != right.exit_code:
        return Difference(
            "exit code",
            Finding(
                what=f"the exit code is {right.exit_code} in {right_label} and {left.exit_code} in {left_label}",
                why="the exit code is part of the behaviour, and the two sides must agree",
                how=f"make {right_label} exit with {left.exit_code}, or re-record the golden if the change is intended",
            ),
        )
    if left.raised != right.raised:
        return Difference(
            "exception",
            Finding(
                what=f"{right_label} raised {right.raised!r} and {left_label} raised {left.raised!r}",
                why="an exception is a behaviour, and the two sides must raise the same one or both return",
                how=f"make {right_label} behave as {left_label} does, or re-record the golden if the change is intended",
            ),
        )
    return (
        text_difference("stdout", left.stdout, right.stdout, left_label, right_label)
        or text_difference("stderr", left.stderr, right.stderr, left_label, right_label)
        or tree_difference(left.tree, right.tree, left_label, right_label)
    )
