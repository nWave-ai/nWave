"""The driven port of a project's plugin lock: read it as a lock or as a refusal, write a whole lock, and take back a write exactly (the bytes it had, or no file)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.plugin_lock import PluginLock
    from nwexpress.domain.plugin_source.refused_lock import RefusedLock


class LockStore(Protocol):
    def read(self) -> PluginLock | RefusedLock: ...

    def write(self, lock: PluginLock) -> None: ...

    def raw(self) -> bytes | None: ...

    def restore(self, raw: bytes | None) -> None: ...
