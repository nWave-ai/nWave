from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.adr.adr_entry import Register


@dataclass(frozen=True)
class AdrResult:
    files: Mapping[str, bytes]
    snapshot: tuple[Mapping[str, str], ...]
    register: Register
