from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription


@dataclass(frozen=True)
class AdrNamed:
    selector: str
    entry: AdrDescription
