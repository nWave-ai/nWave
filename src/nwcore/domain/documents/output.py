from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.output_kind import OutputKind


@dataclass(frozen=True)
class Output:
    kind: OutputKind
    path: str
    data: bytes
