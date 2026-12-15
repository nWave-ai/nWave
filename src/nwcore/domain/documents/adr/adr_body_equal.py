from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr import filename, read_register


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def adr_body_equal(specs: AdrSpecs, key: str, left: bytes, right: bytes) -> bool:
    """Compare ADR meaning while leaving each side's source bytes untouched."""
    parsed_key = filename.parse_adr_filename(specs, "ADR-" + key + ".md")

    def body(data: bytes) -> object:
        entry = (
            read_register.read_entry(specs, parsed_key, "", data)
            if parsed_key is not None
            else None
        )
        return entry.body if entry is not None and entry.body is not None else data

    return body(left) == body(right)
