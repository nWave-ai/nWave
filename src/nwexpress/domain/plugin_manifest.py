"""The manifest of a plugin: its name, version, prefix and contributions, read and checked when the plugin loads.

The reader is pure: it takes the bytes of plugin.toml and returns either the accepted manifest or every defect it finds, each
with what, why and how. A key that is not declared is a defect, so a typo cannot be ignored. The contribution types skills and
agents is reserved for a later slice and refused with the word reserved; skills are read as a list of skill names whose rules (the prefix and the folders) belong to the pack rules of the plugin check. The review rows and the checks a flow names are checked
by later readers, which need the registries; this reader checks the manifest's own form.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.accepted_manifest import AcceptedManifest
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_name import PluginName, is_plugin_name
from nwexpress.domain.plugin_version import PluginVersion, is_plugin_version
from nwexpress.domain.refused_manifest import RefusedManifest


if TYPE_CHECKING:
    from nwexpress.domain.manifest_reading import ManifestReading


DEFAULT_PREFIX = "nw"
DECLARED_KEYS = frozenset({"name", "version", "prefix", "contributes"})
DECLARED_CONTRIBUTIONS = frozenset({"flows", "review_lists", "skills"})
RESERVED_CONTRIBUTIONS = frozenset({"agents"})


@dataclass(frozen=True)
class PluginManifest:
    name: PluginName
    version: PluginVersion
    prefix: str
    flows: tuple[str, ...]
    review_lists: tuple[str, ...]
    skills: tuple[str, ...] = ()
    prefix_declared: bool = False


def read_manifest(content: bytes) -> ManifestReading:
    try:
        data = tomllib.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return RefusedManifest(
            defects=(
                ManifestDefect(
                    what=f"plugin.toml is not valid TOML: {error}",
                    why="the loader reads the manifest before any flow or review row, so nothing of the plugin can be trusted without it",
                    how="fix the syntax named in the error, then load the plugin again",
                ),
            )
        )
    defects: list[ManifestDefect] = []
    defects += _unknown_keys(data, DECLARED_KEYS, "the manifest")
    name = _name_of(data, defects)
    version = _version_of(data, defects)
    prefix = _prefix_of(data, defects)
    flows, review_lists, skills = _contributions_of(data, defects)
    if defects or name is None or version is None:
        return RefusedManifest(defects=tuple(defects))
    return AcceptedManifest(
        manifest=PluginManifest(
            name=name,
            version=version,
            prefix=prefix,
            flows=flows,
            review_lists=review_lists,
            skills=skills,
            prefix_declared="prefix" in data,
        )
    )


def _unknown_keys(
    table: dict, declared: frozenset[str], where: str
) -> list[ManifestDefect]:
    return [
        ManifestDefect(
            what=f"{where} declares the key '{key}', which is not a key of the plugin format",
            why="a key nothing reads would be silently ignored, so the plugin would not do what its author wrote",
            how=f"remove '{key}' or spell it as one of: {', '.join(sorted(declared))}",
        )
        for key in sorted(table)
        if key not in declared
    ]


def _name_of(data: dict, defects: list[ManifestDefect]) -> PluginName | None:
    value = data.get("name")
    if isinstance(value, str) and is_plugin_name(value):
        return PluginName(value)
    defects.append(
        ManifestDefect(
            what=f"the manifest's name is {value!r}, which is not a plugin name",
            why="the name identifies the plugin in the project key, the account folder and every run record that names it",
            how="set name to one or more lowercase words joined by hyphens, such as refactor-flow",
        )
    )
    return None


def _version_of(data: dict, defects: list[ManifestDefect]) -> PluginVersion | None:
    value = data.get("version")
    if isinstance(value, str) and is_plugin_version(value):
        return PluginVersion(value)
    defects.append(
        ManifestDefect(
            what=f"the manifest's version is {value!r}, which is not dotted digits",
            why="the version is pinned in each run that uses the plugin, so a version that cannot be compared cannot be pinned",
            how="set version to dotted digits, such as 1.0.0",
        )
    )
    return None


def _prefix_of(data: dict, defects: list[ManifestDefect]) -> str:
    if "prefix" not in data:
        return DEFAULT_PREFIX
    value = data["prefix"]
    if isinstance(value, str) and is_plugin_name(value) and "-" not in value:
        return value
    defects.append(
        ManifestDefect(
            what=f"the manifest's prefix is {value!r}, which is not one word",
            why="the prefix names the catalog content a plugin brings, so it must be one word that reads as one name",
            how="set prefix to one lowercase word, or remove it to use the default nw",
        )
    )
    return DEFAULT_PREFIX


def _contributions_of(
    data: dict, defects: list[ManifestDefect]
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    table = data.get("contributes", {})
    if not isinstance(table, dict):
        defects.append(
            ManifestDefect(
                what="the manifest's contributes is not a table",
                why="each contribution type is a key of this table, so a value of another shape cannot name any type",
                how="write contributes as a table with the keys flows, review_lists and skills",
            )
        )
        return (), (), ()
    for key in sorted(table):
        if key in RESERVED_CONTRIBUTIONS:
            defects.append(
                ManifestDefect(
                    what=f"the contribution type '{key}' is reserved and no plugin of this slice may declare it",
                    why="agents are reserved for a later slice, so a plugin that declares them cannot be loaded yet",
                    how=f"remove contributes.{key}; reserved means a later slice, the word reserved is the owner's",
                )
            )
    defects += _unknown_keys(
        {
            key: value
            for key, value in table.items()
            if key not in RESERVED_CONTRIBUTIONS
        },
        DECLARED_CONTRIBUTIONS,
        "contributes",
    )
    return (
        _list_of(table, "flows", defects),
        _list_of(table, "review_lists", defects),
        _list_of(table, "skills", defects),
    )


def _list_of(table: dict, key: str, defects: list[ManifestDefect]) -> tuple[str, ...]:
    if key not in table:
        return ()
    value = table[key]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return tuple(value)
    defects.append(
        ManifestDefect(
            what=f"contributes.{key} is {value!r}, which is not a list of names",
            why="each entry names a file of the plugin, so the list must hold text entries only",
            how=f'write contributes.{key} as a list of file names, such as ["express-refactor.toml"]',
        )
    )
    return ()
