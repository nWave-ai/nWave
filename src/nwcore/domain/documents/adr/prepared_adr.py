from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.documents.adr.adr_result import AdrResult
    from nwcore.result.outcome import Built


@dataclass(frozen=True)
class PreparedAdr:
    build: Callable[[], Built[AdrResult]]
