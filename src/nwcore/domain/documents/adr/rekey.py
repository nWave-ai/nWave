from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr import adr_entry


@dataclass(frozen=True)
class RekeyRegisters:
    lane: adr_entry.Register
    trunk: adr_entry.Register

    def successor(self, original: adr_entry.AdrEntry) -> adr_entry.AdrEntry | None:
        trunk_keys = frozenset(entry.key for entry in self.trunk)
        return min(
            (
                entry
                for entry in self.lane
                if entry.key != original.key
                and entry.key.prefix == original.key.prefix
                and entry.body == original.body
                and entry.key not in trunk_keys
            ),
            key=lambda entry: entry.key.number,
            default=None,
        )
