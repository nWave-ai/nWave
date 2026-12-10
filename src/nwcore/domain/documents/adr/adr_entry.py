from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_key import AdrKey


@dataclass(frozen=True)
class AdrEntry:
    key: AdrKey
    path: str
    data: bytes
    body: tuple[str, str, str, str, str] | None
    status: str
    missing: str = ""


Register = tuple[AdrEntry, ...]
