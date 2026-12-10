"""One [[record]] row of a flow pack, lowered: its id and the frozen schema Spec its declaration names."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.schema.spec import Spec


@dataclass(frozen=True)
class FlowRecord:
    id: str
    spec: Spec
