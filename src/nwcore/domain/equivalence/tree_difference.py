"""The first path, in sorted order, at which two output trees disagree: absent on one side, a mode, or the bytes' digest."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.finding import Finding


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.equivalence.tree_entry import TreeEntry


def tree_difference(
    left: Sequence[TreeEntry],
    right: Sequence[TreeEntry],
    left_label: str,
    right_label: str,
) -> Difference | None:
    by_left = {entry.path: entry for entry in left}
    by_right = {entry.path: entry for entry in right}
    for path in sorted(set(by_left) | set(by_right)):
        a, b = by_left.get(path), by_right.get(path)
        if a is None or b is None:
            present, absent = (
                (left_label, right_label) if b is None else (right_label, left_label)
            )
            return _finding(
                f"{path} is written by {present} and absent from {absent}",
                left_label,
                right_label,
            )
        if a.mode != b.mode:
            return _finding(
                f"{path} has mode {b.mode:04o} in {right_label} and {a.mode:04o} in {left_label}",
                left_label,
                right_label,
            )
        if a.sha256 != b.sha256:
            return _finding(
                f"{path} holds different bytes: sha256 {b.sha256} in {right_label}, {a.sha256} in {left_label}",
                left_label,
                right_label,
            )
    return None


def _finding(what: str, left_label: str, right_label: str) -> Difference:
    return Difference(
        "output tree",
        Finding(
            what=what,
            why="the files a run writes are part of its behaviour, and the two sides must write the same bytes",
            how=f"make {right_label} write the file {left_label} writes, or re-record the golden if the change is intended",
        ),
    )
