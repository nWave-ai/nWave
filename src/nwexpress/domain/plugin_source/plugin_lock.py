"""The lock of a project: one entry per plugin name, held as an ordered tuple so that equal locks are equal values.

Adding a plugin replaces the entry of its name and keeps every other entry. The order of the entries is the order of the names,
so a lock built in any order is the same lock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.lock_entry import LockEntry


@dataclass(frozen=True)
class PluginLock:
    entries: tuple[tuple[PluginName, LockEntry], ...] = ()

    def entry_for(self, name: PluginName) -> LockEntry | None:
        for entry_name, entry in self.entries:
            if entry_name == name:
                return entry
        return None

    def without_entry(self, name: PluginName) -> PluginLock:
        return PluginLock(tuple(pair for pair in self.entries if pair[0] != name))

    def with_entry(self, name: PluginName, entry: LockEntry) -> PluginLock:
        kept = tuple(pair for pair in self.entries if pair[0] != name)
        ordered = sorted((*kept, (name, entry)), key=lambda pair: pair[0].value)
        return PluginLock(tuple(ordered))
