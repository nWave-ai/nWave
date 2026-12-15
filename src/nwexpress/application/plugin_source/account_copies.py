"""The driven port of the account copies of plugins: install one plugin version's files as the whole copy of that version, hold the previous copy while an add runs so a refused add puts it back exactly, or remove it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_version import PluginVersion


class AccountCopies(Protocol):
    def install(
        self, name: PluginName, version: PluginVersion, files: Mapping[str, bytes]
    ) -> None: ...

    def remove(self, name: PluginName, version: PluginVersion) -> None: ...

    def hold(self, name: PluginName, version: PluginVersion) -> None: ...

    def unhold(self, name: PluginName, version: PluginVersion) -> None: ...

    def release(self, name: PluginName, version: PluginVersion) -> None: ...
