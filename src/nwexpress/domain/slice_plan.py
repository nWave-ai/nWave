"""The slices one delivery declares: their titles in request order, and the candidate each earlier slice was accepted at.

A plan is a value: accepting the current slice returns the next plan. It says which slice is current, and the candidate
identity each accepted slice was accepted at, which is what the next slice's packet is judged against. It does no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.slice_acceptance import SliceAcceptance
from nwexpress.domain.slice_not_advanceable import SliceNotAdvanceable


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity


MIN_SLICES = 2


@dataclass(frozen=True)
class SlicePlan:
    titles: tuple[str, ...]
    accepted: tuple[SliceAcceptance, ...] = ()

    @classmethod
    def of(cls, titles: tuple[str, ...]) -> SlicePlan:
        if len(titles) < MIN_SLICES:
            raise ValueError(f"a slice plan needs at least {MIN_SLICES} slices")
        return cls(titles)

    @property
    def count(self) -> int:
        return len(self.titles)

    @property
    def current(self) -> int:
        return len(self.accepted) + 1

    @property
    def title(self) -> str:
        return self.titles[self.current - 1]

    @property
    def can_advance(self) -> bool:
        return self.current < self.count

    @property
    def last_accepted(self) -> SliceAcceptance | None:
        return self.accepted[-1] if self.accepted else None

    def accept(self, candidate: Identity) -> SlicePlan:
        """The plan with the current slice accepted at candidate; SliceNotAdvanceable for the last slice."""
        if not self.can_advance:
            raise SliceNotAdvanceable(
                f"slice {self.current} of {self.count} is the last slice"
            )
        return SlicePlan(
            self.titles,
            (*self.accepted, SliceAcceptance(self.current, candidate)),
        )

    def listing(self, current_state: str) -> tuple[str, ...]:
        """The status lines of the plan: the current slice first with current_state, then every other slice in request order.

        An earlier slice reads 'accepted' and a later one 'not started'. Pure: no I/O, no clock, no review log.
        """
        current = (
            f"slice {self.current} of {self.count}: {self.title} ({current_state})"
        )
        others = tuple(
            f"slice {number} of {self.count}: {self.titles[number - 1]} "
            f"({'accepted' if number < self.current else 'not started'})"
            for number in range(1, self.count + 1)
            if number != self.current
        )
        return (current, *others)
