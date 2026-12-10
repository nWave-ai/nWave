from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_key import AdrKey


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription


def recorded_adr(register, predecessor: AdrDescription) -> AdrDescription | None:
    recorded = predecessor.status.successor
    return next(
        (
            entry
            for entry in register
            if entry.identity == recorded
            or (isinstance(entry.identity, AdrKey) and entry.identity.text == recorded)
        ),
        None,
    )
