"""The accepted reading of a plugin manifest: the manifest itself.

The manifest type is imported for annotations only, so the reader that builds this value can import it without a cycle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_manifest import PluginManifest


@dataclass(frozen=True)
class AcceptedManifest:
    manifest: PluginManifest
