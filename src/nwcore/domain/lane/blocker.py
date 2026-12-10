"""One condition that keeps a delivery from being reclaimed: its kind and the path or commit it names."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.lane.blocker_kind import BlockerKind


@dataclass(frozen=True)
class Blocker:
    kind: BlockerKind
    subject: str
