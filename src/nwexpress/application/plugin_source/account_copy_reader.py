"""The driven port that reads an account copy: the files of one plugin version, None when its folder is missing, or the defect of a folder that cannot be read."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.manifest_defect import ManifestDefect
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_version import PluginVersion


class AccountCopyReader(Protocol):
    def read(
        self, name: PluginName, version: PluginVersion
    ) -> Mapping[str, bytes] | ManifestDefect | None: ...
