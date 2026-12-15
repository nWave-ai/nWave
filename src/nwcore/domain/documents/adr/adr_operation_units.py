from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_add import AdrAdd
    from nwcore.domain.documents.adr.adr_description import AdrDescription
    from nwcore.domain.documents.adr.adr_named import AdrNamed
    from nwcore.domain.documents.adr.unavailable import Unavailable


@dataclass(frozen=True)
class AdrOperationUnits:
    selection: AdrAdd | AdrNamed
    body: tuple[str | Unavailable, ...]
    status: str
    prefix: str | Unavailable
    position: int
    equal: AdrDescription | None
