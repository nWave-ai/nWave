"""The plugins in effect for a project: the key's list, or every plugin the project loads while the key is absent.

A switch that changes nothing writes nothing, so the config keeps its bytes. A flow a plugin provides is started only while that
plugin is in effect; a refusal names the verb that enables it. The plugin's files are read from its account copy, which the loader
checks whole before it is used. The plugins are the ones the project's lock names. The account home is passed in by the caller,
which owns the read of the home folder.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.plugin_check.shown_name import shown_defect, shown_name
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.plugins.load_standing import LoadStanding
from nwexpress.infrastructure.plugins.plugin_flow_lookup import PluginFlowLookup
from nwexpress.infrastructure.plugins.plugin_folder import read_plugins
from nwexpress.infrastructure.plugins.plugin_folder_refusal import (
    PluginFolderRefusal,
    as_refusal,
)
from nwexpress.infrastructure.plugins.project_key import (
    read_plugins_key,
    write_plugins_key,
)


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.infrastructure.plugins.loaded_plugin import LoadedPlugin


@dataclass(frozen=True)
class PluginFlow:
    """A flow a plugin provides: the plugin, its version, the schema of the flow and every file of the copy in use."""

    plugin: str
    version: str
    schema: Path
    pack_files: dict[str, bytes]


def names_in_effect(project_root: Path, loaded: list[str]) -> list[str]:
    """The plugin names in effect: the key's names, or every loaded plugin name when the key is absent."""
    key = read_plugins_key(project_root)
    return list(loaded) if key is None else list(key)


def _plugins(project_root: Path, home: Path) -> list[LoadedPlugin]:
    try:
        return read_plugins(project_root, home)
    except PluginFolderRefusal as error:
        raise as_refusal(error) from None


def plugin_standing(
    project_root: Path,
    name: str,
    home: Path,
    loaded: tuple[str, ...] | None = None,
) -> LoadStanding:
    """Where the named plugin stands: a plugin the lock does not name is in no effect, whatever the key lists.

    `loaded` is the plugin names a caller already read in this command; None makes this call load once."""
    names = (
        [plugin.name for plugin in _plugins(project_root, home)]
        if loaded is None
        else list(loaded)
    )
    if name not in names:
        return LoadStanding.NOT_LOADED
    if name in names_in_effect(project_root, names):
        return LoadStanding.IN_EFFECT
    return LoadStanding.OUT_OF_EFFECT


def switch(project_root: Path, loaded: list[str], name: str, enable: bool) -> bool:
    """Enable or disable one plugin for the project; True when the key was written, False when nothing changed."""
    current = names_in_effect(project_root, loaded)
    target = [other for other in current if other != name]
    if enable:
        target.append(name)
    if target == current:
        return False
    write_plugins_key(project_root, target)
    return True


def plugin_flow_named(project_root: Path, flow: str, home: Path) -> PluginFlowLookup:
    """The plugin's flow with this name (flow None when no plugin provides it), with the plugin names the lookup loaded.

    A flow a plugin provides is refused while that plugin is out of effect for the project, and while its entry waits for an approval.
    """
    plugins = _plugins(project_root, home)
    loaded = tuple(plugin.name for plugin in plugins)
    for plugin in plugins:
        if flow not in plugin.flows:
            continue
        if plugin.name not in names_in_effect(project_root, [p.name for p in plugins]):
            raise Refusal(
                refusal_id=RefusalId.MISSING_FACT,
                what=f"the flow '{shown_name(flow)}' belongs to the plugin '{shown_name(plugin.name)}', which is out of effect in this project",
                why="a plugin's flow starts only while the plugin is in effect; the project's key switches it off",
                how=f"nwave-ai plugin enable {shown_name(plugin.name)}",
            )
        if plugin.awaiting is not None:
            waiting = shown_defect(plugin.awaiting)
            raise Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=waiting.what,
                why=waiting.why,
                how=waiting.how,
            )
        return PluginFlowLookup(
            flow=PluginFlow(
                plugin=plugin.name,
                version=plugin.version,
                schema=plugin.folder / f"{flow}.toml",
                pack_files={
                    path.name: path.read_bytes()
                    for path in sorted(plugin.folder.iterdir())
                    if path.is_file()
                },
            ),
            loaded=loaded,
        )
    return PluginFlowLookup(flow=None, loaded=loaded)
