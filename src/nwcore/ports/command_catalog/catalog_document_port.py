"""The port that yields one decoded command-catalog document, or the refusal that it cannot be read or decoded."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.result.outcome import Built, Refused


class CatalogDocumentPort(Protocol):
    def read(self, path: str) -> Built[Mapping] | Refused: ...
