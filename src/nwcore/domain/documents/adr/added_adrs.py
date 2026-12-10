from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr import filename


if TYPE_CHECKING:
    from collections.abc import Container, Mapping

    from nwcore.domain.documents.adr.specs import AdrSpecs


def added_adrs(
    specs: AdrSpecs, base: Container[str], side: Mapping[str, bytes]
) -> dict[str, bytes]:
    """Project newly added ADR keys to their retained source bytes."""
    return {
        key.text: data
        for path, data in side.items()
        if path not in base
        for key in (filename.parse_adr_filename(specs, path.rsplit("/", 1)[-1]),)
        if key is not None
    }
