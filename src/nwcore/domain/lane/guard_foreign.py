"""The refusal of the guard's place: a reference-transaction hook there that nwexpress did not write."""

from __future__ import annotations


class GuardForeign(Exception):
    """The reference-transaction hook at target is not written by nwexpress, so the guard is not installed there."""

    def __init__(self, target: object) -> None:
        super().__init__(str(target))
        self.target = target
