"""One accepted slice: its number and the candidate identity the reviewer accepted it at."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity


@dataclass(frozen=True)
class SliceAcceptance:
    slice: int
    candidate: Identity
