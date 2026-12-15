"""A candidate that could be read: its identity, and every weaker answer the reader had to fall back to."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity


@dataclass(frozen=True)
class Observed:
    identity: Identity
    notes: tuple[str, ...] = ()
