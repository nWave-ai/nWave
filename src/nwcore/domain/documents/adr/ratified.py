from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.output import Output


@dataclass(frozen=True)
class Ratified:
    """The writes of one ratification, record first; the ADR status line changes last."""

    outputs: tuple[Output, ...]
