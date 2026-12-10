from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.unavailable import Unavailable
from nwcore.text.normalize import normalize


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def body_units(specs: AdrSpecs, row, index: int) -> tuple:
    units = specs.body_units(row, f"{specs.row_path}[{index}]")
    return tuple(
        value if name == "title" or isinstance(value, Unavailable) else normalize(value)
        for name, value in units.items()
    )
