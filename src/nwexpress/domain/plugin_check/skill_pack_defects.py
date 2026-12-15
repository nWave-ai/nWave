"""The rules of a skills pack: what a plugin that carries skills must hold, judged from the manifest and the folder contents.

A plugin carries skills as folders skills/NAME/ of plain files, each with a SKILL.md. The manifest names the skills
(contributes.skills) and the prefix of the plugin (prefix), which every skill name starts with. The prefix nw belongs to the package of
nWave. A plugin that declares no skill and holds no skills/ folder is not a pack, and none of these rules applies to it. Every
defect is returned in one pass, each with what, why and how, so the author fixes the pack once. Pure: names and bytes go in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_manifest import DEFAULT_PREFIX
from nwexpress.domain.plugin_name import is_plugin_name


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_manifest import PluginManifest


SKILLS_FOLDER = "skills"
SKILL_DOCUMENT = "SKILL.md"


def skill_pack_defects(
    manifest: PluginManifest,
    names: tuple[str, ...],
    nested: tuple[str, ...],
    documents: Mapping[str, bytes],
) -> list[ManifestDefect]:
    """The defects of the skills pack a folder holds, or an empty list when the folder is no pack and breaks no rule."""
    folders = _folders_of(names)
    below_skills = [entry for entry in nested if entry.startswith(f"{SKILLS_FOLDER}/")]
    if not manifest.skills and not folders and not below_skills:
        return []
    defects: list[ManifestDefect] = []
    defects += _prefix_defects(manifest)
    for skill in manifest.skills:
        defects += _skill_defects(manifest, skill, names, folders, documents)
    defects += [
        _undeclared(folder)
        for folder in sorted(folders)
        if folder not in manifest.skills
    ]
    defects += [_too_deep(entry) for entry in below_skills]
    return defects


def _folders_of(names: tuple[str, ...]) -> set[str]:
    return {
        parts[1]
        for name in names
        if (parts := name.split("/"))[0] == SKILLS_FOLDER and len(parts) == 3
    }


def _prefix_defects(manifest: PluginManifest) -> list[ManifestDefect]:
    if not manifest.skills:
        return []
    if not manifest.prefix_declared:
        return [
            ManifestDefect(
                what="the plugin carries skills but plugin.toml declares no key 'prefix'",
                why="the prefix is how the skills of a plugin are told from the skills of nWave and of other plugins, so a pack must name its own",
                how=f'add prefix = "acme" (one lowercase word of your own, not {DEFAULT_PREFIX}) to plugin.toml and start every skill name with it',
            )
        ]
    if manifest.prefix == DEFAULT_PREFIX:
        return [
            ManifestDefect(
                what=f"the plugin carries skills under the prefix '{DEFAULT_PREFIX}', which belongs to the package of nWave",
                why="a skill that starts with the prefix nw would be taken for one of nWave's own and the installer of nWave manages that prefix",
                how="choose a prefix of your own, one lowercase word, in plugin.toml and rename the skills to start with it",
            )
        ]
    return []


def _skill_defects(
    manifest: PluginManifest,
    skill: str,
    names: tuple[str, ...],
    folders: set[str],
    documents: Mapping[str, bytes],
) -> list[ManifestDefect]:
    defects: list[ManifestDefect] = []
    if not is_plugin_name(skill) or not skill.startswith(f"{manifest.prefix}-"):
        defects.append(
            ManifestDefect(
                what=f"the skill '{skill}' does not start with the prefix '{manifest.prefix}-' of the plugin",
                why="the prefix is how the skills of a plugin are told from the skills of nWave and of other plugins",
                how=f"rename the skill and its folder to start with {manifest.prefix}-, using lowercase words joined by hyphens, or change the prefix in plugin.toml",
            )
        )
    if skill not in folders:
        defects.append(
            ManifestDefect(
                what=f"the manifest declares the skill '{skill}' but the folder {SKILLS_FOLDER}/{skill}/ is not in the plugin",
                why="a skill the manifest names must be shipped, or the install would claim a skill it cannot write",
                how=f"add {SKILLS_FOLDER}/{skill}/{SKILL_DOCUMENT} to the plugin, or remove '{skill}' from contributes.skills",
            )
        )
        return defects
    document = f"{SKILLS_FOLDER}/{skill}/{SKILL_DOCUMENT}"
    if document not in names:
        defects.append(
            ManifestDefect(
                what=f"the skill folder {SKILLS_FOLDER}/{skill}/ holds no {SKILL_DOCUMENT}",
                why=f"the host reads a skill from its {SKILL_DOCUMENT}, so a folder without one is no skill",
                how=f"add {document} with a frontmatter that names the skill",
            )
        )
        return defects
    found = frontmatter_name(documents.get(document, b""))
    if found != skill:
        defects.append(
            ManifestDefect(
                what=f"the frontmatter of {document} names the skill '{found}', and its folder is '{skill}'",
                why="the host knows a skill by the name in its frontmatter, so a name that differs from the folder would install a skill the receipt does not match",
                how=f"set name: {skill} in the frontmatter of {document}",
            )
        )
    return defects


def _undeclared(folder: str) -> ManifestDefect:
    return ManifestDefect(
        what=f"the folder {SKILLS_FOLDER}/{folder}/ is not declared in contributes.skills",
        why="an install writes the skills the manifest names, so a folder the manifest does not name would be shipped and never installed",
        how=f'add "{folder}" to contributes.skills in plugin.toml, or remove the folder',
    )


def _too_deep(entry: str) -> ManifestDefect:
    return ManifestDefect(
        what=f"the plugin holds the entry '{entry}', which is not a plain file directly inside {SKILLS_FOLDER}/NAME/",
        why="a skill is a folder of plain files one level below skills/, and the install copies those files only",
        how=f"move the files of '{entry}' into {SKILLS_FOLDER}/NAME/ itself, or remove the entry",
    )


def frontmatter_name(content: bytes) -> str | None:
    """The `name:` of the frontmatter of a SKILL.md, or None when the document has no frontmatter or no name in it."""
    try:
        lines = content.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        key, separator, value = line.partition(":")
        if separator and key.strip() == "name":
            return value.strip().strip("\"'")
    return None
