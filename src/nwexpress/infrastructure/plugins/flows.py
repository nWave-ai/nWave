"""The flows a project can start, each with its origin: the base flows of the package, or the plugin that provides it.

A flow a plugin provides is never listed as a base flow, enabled or not, so disabling the plugin removes that flow from the listing.
A plugin flow names its plugin, its version and the installed copy it was read from. A plugin copy that is refused
at load refuses the listing with every defect. A plugin that waits for its approval is not listed, and the listing returns its reason
beside the rows; its flow is never listed as a base flow either. Listing reads the project and the home and writes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.plugin_check.shown_name import shown_name
from nwexpress.infrastructure.package_paths import PackagePaths
from nwexpress.infrastructure.plugins.plugin_folder import read_plugins
from nwexpress.infrastructure.plugins.plugins_in_effect import names_in_effect


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.manifest_defect import ManifestDefect
    from nwexpress.infrastructure.plugins.loaded_plugin import LoadedPlugin

BASE = "base"
INSTALLED = "installed copy"


def base_flow_names() -> list[str]:
    """The flows the package ships as base flows: the schema files of nwexpress."""
    return sorted(path.stem for path in PackagePaths.SCHEMAS.glob("*.toml"))


def flow_rows(
    project_root: Path, home: Path
) -> tuple[list[tuple[str, str]], list[ManifestDefect]]:
    """Each flow in effect as (name, origin) in name order, and the reason of each plugin in effect that waits for its approval.

    Raises the loader's refusal when a copy in use is refused."""
    plugins = read_plugins(project_root, home)
    plugin_flows = _flows_provided_by(plugins)
    in_effect = set(names_in_effect(project_root, [plugin.name for plugin in plugins]))
    rows = {name: BASE for name in base_flow_names() if name not in plugin_flows}
    waiting: list[ManifestDefect] = []
    for plugin in plugins:
        if plugin.name not in in_effect:
            continue
        if plugin.awaiting is not None:
            waiting.append(plugin.awaiting)
            continue
        for flow in plugin.flows:
            rows[flow] = (
                f"{shown_name(plugin.name)} {shown_name(plugin.version)} ({INSTALLED})"
            )
    return sorted(rows.items()), waiting


def _flows_provided_by(plugins: list[LoadedPlugin]) -> set[str]:
    return {flow for plugin in plugins for flow in plugin.flows}
