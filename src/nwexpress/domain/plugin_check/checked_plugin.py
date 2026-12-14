"""The evidence that a plugin folder passed every check: its accepted manifest with its files."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_check.plugin_files import PluginFiles
    from nwexpress.domain.plugin_manifest import PluginManifest


@dataclass(frozen=True)
class CheckedPlugin:
    manifest: PluginManifest
    files: PluginFiles
