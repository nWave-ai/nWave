"""The answer of a lookup of a plugin flow by name: the flow, and the plugin names the lookup loaded on the way."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.infrastructure.plugins.plugins_in_effect import PluginFlow


@dataclass(frozen=True)
class PluginFlowLookup:
    """`flow` is None when no loaded plugin provides the name. `loaded` is None when the lookup read no lock at all (a path or an
    empty name never belongs to a plugin), so a later question about where a plugin stands must load once itself."""

    flow: PluginFlow | None
    loaded: tuple[str, ...] | None
