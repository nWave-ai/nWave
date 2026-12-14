"""The one pure check of a plugin folder: every defect of the folder at once, or the checked plugin.

The check judges every plain file by the file-name rule, the entries by case folding and by nested entries, and the folder by its
file count. Then it judges the manifest (read_manifest), each rows file (read_question_rows; the refactor list's rows must be the
closed rows of the base catalog) and each flow (every verify name must be a registered check). A folder that cannot be read whole
is one defect, and nothing else of it is judged. A TOML file the reader could not read is one defect and its rules are not judged;
a file that is not TOML is judged by its name only, never by its bytes. Every defect of every part is returned, in that order, each
with what, why and how, and every name in a defect is shown through shown_name, so each defect is one line. Pure: the folder's
contents go in; the checked plugin or the refusal comes out. The check reads no home folder, no project configuration and no
network.
"""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING, Any

from nwcore.result.outcome import Refused
from nwcore.review.questions_data import DOCUMENT
from nwcore.review.read_questions import read_question_rows
from nwexpress.domain.accepted_manifest import AcceptedManifest
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.checked_plugin import CheckedPlugin
from nwexpress.domain.plugin_check.plugin_file_name import file_name_defect
from nwexpress.domain.plugin_check.plugin_files import (
    MANIFEST,
    TOML_SUFFIX,
    PluginFiles,
    is_flow_name,
    is_rows_name,
)
from nwexpress.domain.plugin_check.shown_name import shown_defect, shown_name
from nwexpress.domain.plugin_check.skill_pack_defects import skill_pack_defects
from nwexpress.domain.plugin_check.unlistable_folder import UnlistableFolder
from nwexpress.domain.plugin_manifest import read_manifest
from nwexpress.domain.refused_manifest import RefusedManifest
from nwexpress.domain.registered_checks import is_registered, registered_names


if TYPE_CHECKING:
    from nwexpress.domain.plugin_check.folder_contents import FolderContents


MAX_FILES = 64
REFACTOR_LIST = "refactor"
# The closed rows of the refactor list are data of the base catalog; a plugin's refactor rows must be those rows.
CLOSED_REFACTOR_IDS = tuple(
    row["id"] for row in DOCUMENT["questions"] if row["list"] == REFACTOR_LIST
)


def check_plugin_files(
    folder: FolderContents | UnlistableFolder,
) -> CheckedPlugin | RefusedManifest:
    if isinstance(folder, UnlistableFolder):
        return RefusedManifest(defects=(shown_defect(unlistable_defect(folder)),))
    reading = _manifest_reading(folder)
    defects = [
        *_unreadable_defects(folder),
        *_name_defects(folder),
        *_case_defects(folder),
        *_nested_defects(folder),
        *_count_defects(folder),
        *(reading.defects if isinstance(reading, RefusedManifest) else ()),
        *(
            skill_pack_defects(
                reading.manifest,
                folder.names,
                folder.nested,
                dict(folder.skill_documents),
            )
            if isinstance(reading, AcceptedManifest)
            else ()
        ),
        *(
            defect
            for name, content in folder.toml
            if is_rows_name(name)
            for defect in _rows_defects(name, content)
        ),
        *(
            defect
            for name, content in folder.toml
            if is_flow_name(name)
            for defect in _flow_defects(name, content)
        ),
    ]
    if defects or not isinstance(reading, AcceptedManifest):
        return RefusedManifest(defects=tuple(shown_defect(d) for d in defects))
    return CheckedPlugin(manifest=reading.manifest, files=PluginFiles(folder.names))


def unlistable_defect(folder: UnlistableFolder) -> ManifestDefect:
    return ManifestDefect(
        what=f"the plugin folder cannot be read whole: {folder.reason}",
        why="the check judges every entry of a plugin folder, so a folder whose entries cannot be read cannot be judged",
        how="make the folder and its files readable by the user who runs the check, then run the check again",
    )


def _manifest_reading(folder: FolderContents) -> AcceptedManifest | RefusedManifest:
    if folder.is_unreadable(MANIFEST):
        # The unreadable defect names the manifest; a reading of its empty bytes would only add misleading defects.
        return RefusedManifest(defects=())
    return read_manifest(folder.file(MANIFEST))


def _unreadable_defects(folder: FolderContents) -> list[ManifestDefect]:
    return [
        ManifestDefect(
            what=f"the file {shown_name(name)} cannot be read: {reason}",
            why="the manifest, the review rows and the flows of a plugin are read whole, so a file that cannot be read leaves its rules unchecked",
            how=f"make {shown_name(name)} readable by the user who runs the check, or write it again as valid TOML",
        )
        for name, reason in folder.unreadable
    ]


def _name_defects(folder: FolderContents) -> list[ManifestDefect]:
    return [
        defect
        for name in folder.names
        if (defect := file_name_defect(name)) is not None
    ]


def _case_defects(folder: FolderContents) -> list[ManifestDefect]:
    groups: dict[str, list[str]] = {}
    for name in (*folder.names, *folder.nested):
        groups.setdefault(name.casefold(), []).append(name)
    return [_case_defect(names) for names in groups.values() if len(names) > 1]


def _case_defect(names: list[str]) -> ManifestDefect:
    quoted = " and ".join(f"'{shown_name(name)}'" for name in names)
    return ManifestDefect(
        what=f"the entries {quoted} are equal under case folding",
        why="a plugin is installed on disks that ignore letter case, where one of these entries would overwrite the other",
        how="rename one of the entries so that no two entries of the folder are equal when case is ignored",
    )


def _nested_defects(folder: FolderContents) -> list[ManifestDefect]:
    return [
        ManifestDefect(
            what=f"the plugin folder holds the entry '{shown_name(name)}', which is not a plain file (a subfolder, a link or another special entry)",
            why="a plugin is a flat folder of files, and the loader reads no entry that is not a plain file, so what the entry holds would be ignored",
            how=f"move the files of '{shown_name(name)}' into the plugin folder itself, or remove the entry",
        )
        for name in folder.nested
        if not name.startswith("skills/")
    ]


def _count_defects(folder: FolderContents) -> list[ManifestDefect]:
    count = len(folder.names)
    if count <= MAX_FILES:
        return []
    return [
        ManifestDefect(
            what=f"the plugin folder holds {count} files, more than the {MAX_FILES} a plugin may hold",
            why="the loader reads a plugin folder whole, so a folder of more files than the limit cannot be read within it",
            how=f"remove files until the folder holds {MAX_FILES} or fewer",
        )
    ]


def _decoded(name: str, content: bytes) -> dict[str, Any] | ManifestDefect:
    try:
        return tomllib.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return ManifestDefect(
            what=f"the file {shown_name(name)} does not decode: {error}",
            why="a review row or a flow of a plugin is read from that file",
            how=f"write {shown_name(name)} as valid TOML",
        )


def _rows_defects(name: str, content: bytes) -> list[ManifestDefect]:
    document = _decoded(name, content)
    if isinstance(document, ManifestDefect):
        return [document]
    defects: list[ManifestDefect] = []
    read = read_question_rows(document)
    if isinstance(read, Refused):
        defects.extend(
            ManifestDefect(what=defect.what, why=defect.why, how=defect.how)
            for defect in read.defects
        )
    for table in document.get("questions", []):
        if (
            isinstance(table, dict)
            and table.get("list") == REFACTOR_LIST
            and table.get("id") not in CLOSED_REFACTOR_IDS
        ):
            row = shown_name(str(table.get("id")))
            defects.append(
                ManifestDefect(
                    what=f"the row {row} of {shown_name(name)} is not one of the closed refactor rows",
                    why="the refactor list is a closed set of rows that the reviewer answers; a row outside it is a second list",
                    how=f"rename the row to one of {', '.join(CLOSED_REFACTOR_IDS)}, or remove it",
                )
            )
    return defects


def _flow_defects(name: str, content: bytes) -> list[ManifestDefect]:
    document = _decoded(name, content)
    if isinstance(document, ManifestDefect):
        return [document]
    flow = shown_name(name[: -len(TOML_SUFFIX)])
    defects: list[ManifestDefect] = []
    for step in document.get("step", []):
        if not isinstance(step, dict):
            continue
        for field in step.get("field", []):
            verify = field.get("verify") if isinstance(field, dict) else None
            if verify is not None and not is_registered(verify):
                defects.append(
                    ManifestDefect(
                        what=f"the flow {flow} names the check '{shown_name(str(verify))}' in the field '{shown_name(str(field.get('name')))}', which the base does not register",
                        why="a check a flow names runs in the verification module; a name that module does not register checks nothing",
                        how=f"name one of the registered checks: {', '.join(registered_names())}",
                    )
                )
    return defects
