from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


@dataclass(frozen=True)
class Unavailable:
    """A value whose producer failed: it carries the defect that stopped it and is no downstream value."""

    defect: Defect
