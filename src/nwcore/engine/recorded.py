"""An accepted record: the record appended, what is offered next, the warnings it carries, the steps it made stale, and the
stale steps it replayed from their kept submissions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.journal.record import Record
    from nwcore.mode import StepSpec


@dataclass(frozen=True)
class Recorded:
    record: Record
    next_step: StepSpec | None
    remaining: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    stale: tuple[str, ...] = ()
    replayed: tuple[Recorded, ...] = ()
