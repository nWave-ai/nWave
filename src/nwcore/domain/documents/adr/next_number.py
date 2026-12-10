from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_key import AdrKey


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.documents.adr.adr_entry import AdrEntry


def next_number(register: Iterable[AdrEntry | AdrKey], prefix: str) -> int:
    keys = (entry if isinstance(entry, AdrKey) else entry.key for entry in register)
    return 1 + max((key.number for key in keys if key.prefix == prefix), default=0)
