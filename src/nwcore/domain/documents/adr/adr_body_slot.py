from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_key import AdrKey


@dataclass(frozen=True)
class AdrBodySlot:
    row: int
    field: str
    text: str
    changed: bool
    key: AdrKey | None = None

    @property
    def identity(self):
        return (self.key if self.key is not None else self.row, self.field)
