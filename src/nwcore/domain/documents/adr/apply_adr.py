from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.prepare_adr import prepare_adr
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def apply_adr(specs: AdrSpecs, register, rows):
    prepared = prepare_adr(specs, register, rows)
    return prepared if isinstance(prepared, Refused) else prepared.value.build()
