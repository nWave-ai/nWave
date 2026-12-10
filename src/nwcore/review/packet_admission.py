"""Whether a candidate is frozen for review: not while a finding waits, and not again when it is already frozen.

The sum type PacketAdmission and its three variants stay in this one file, as the owner's layout rule requires.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.review_facts import ReviewFacts


@dataclass(frozen=True)
class PacketFrozen:
    """The observed candidate is frozen for review: it is new, and nothing waits."""


@dataclass(frozen=True)
class PacketRepeated:
    """The observed candidate is the one the latest packet froze: nothing new is recorded."""


@dataclass(frozen=True)
class PacketRefused:
    """A finding waits; its identifiers are kept in journal order for the wording."""

    waiting: tuple[str, ...]


PacketAdmission = PacketFrozen | PacketRepeated | PacketRefused


def admit_packet(facts: ReviewFacts) -> PacketAdmission:
    if facts.open_finding_ids:
        return PacketRefused(facts.open_finding_ids)
    if facts.frozen == facts.current:
        return PacketRepeated()
    return PacketFrozen()
