"""The safe unpack of a plugin archive: a pure function over the zip bytes held in memory, so nothing is written before every check.

It reads only the entries below TOP/plugin/, where TOP is the one top folder of the zip. Every defect is collected in one pass:
an entry name with an empty, . or .. segment, a leading slash, a backslash, a colon, a NUL or a control character; more than one
top folder; no plugin/ folder. A link or a subfolder under plugin/ is a nested entry, which the one plugin check refuses, except the folders skills/ and skills/NAME/ and the plain files directly in the latter, which a pack of skills holds. The
limits are checked on the declared size before each read and counted again on the bytes actually read: 32 MiB of archive,
10000 entries, 1 MiB per file and 4 MiB in total. The names that survive are judged by the file-name rule of the plugin check,
which also judges the file count.
"""

from __future__ import annotations

import io
import stat
import zipfile
from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.shown_name import shown_name
from nwexpress.domain.plugin_source.refused_archive import RefusedArchive
from nwexpress.domain.plugin_source.unpacked_plugin import UnpackedPlugin


if TYPE_CHECKING:
    from zipfile import ZipInfo


ARCHIVE_LIMIT = 32 * 1024 * 1024
ENTRY_LIMIT = 10_000
FILE_LIMIT = 1024 * 1024
TOTAL_LIMIT = 4 * 1024 * 1024
PLUGIN_FOLDER = "plugin"
_UNSAFE_CHARACTERS = frozenset("\\:\x00")
_UNREADABLE = (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError)


def unpack_plugin_archive(archive: bytes) -> UnpackedPlugin | RefusedArchive:
    if len(archive) > ARCHIVE_LIMIT:
        return _refused(
            _defect(
                f"the archive is {len(archive)} bytes, more than the {ARCHIVE_LIMIT} bytes a plugin may be",
                "a plugin archive is read whole in memory, and a larger one is not a plugin",
                "publish a plugin folder in a repository whose archive of the commit is under 32 MiB",
            )
        )
    try:
        zipped = zipfile.ZipFile(io.BytesIO(archive))
    except (zipfile.BadZipFile, OSError):
        return _refused(
            _defect(
                "the archive of the commit is not a zip file",
                "a plugin is fetched as the zip archive of its commit, and nothing else is read",
                "rerun the same nwave-ai plugin add command; if it repeats, the host did not send the zip of the commit",
            )
        )
    with zipped:
        return _unpack_members(zipped)


def _unpack_members(zipped: zipfile.ZipFile) -> UnpackedPlugin | RefusedArchive:
    infos = zipped.infolist()
    defects: list[ManifestDefect] = []
    if not infos:
        return _refused(
            _defect(
                "the archive holds no entries",
                "a plugin archive holds a top folder with plugin/ in it",
                "publish the plugin folder in the repository and rerun the add",
            )
        )
    if len(infos) > ENTRY_LIMIT:
        defects.append(
            _defect(
                f"the archive lists {len(infos)} entries, more than {ENTRY_LIMIT}",
                "a plugin archive is read in one pass with a bounded listing",
                "remove the entries that are not the plugin from the repository",
            )
        )
    tops: set[str] = set()
    safe: list[tuple[ZipInfo, list[str]]] = []
    for info in infos:
        parts = info.filename.rstrip("/").split("/")
        if _unsafe(info.filename, parts):
            defects.append(_unsafe_defect(info.filename))
            continue
        tops.add(parts[0])
        safe.append((info, parts))
    defects.extend(_structure_defects(tops, safe))
    files, nested, reading = _read_plugin_entries(zipped, safe)
    defects.extend(reading)
    if defects:
        return _refused(*defects)
    return UnpackedPlugin(
        files=tuple(sorted(files.items())), nested=tuple(sorted(nested))
    )


def _structure_defects(
    tops: set[str], safe: list[tuple[ZipInfo, list[str]]]
) -> list[ManifestDefect]:
    defects: list[ManifestDefect] = []
    if len(tops) > 1:
        defects.append(
            _defect(
                f"the archive has {len(tops)} top folders: {', '.join(sorted(shown_name(top) for top in tops))}",
                "a plugin repository has one top folder, which holds plugin/",
                "publish the repository archive with one top folder",
            )
        )
    if not any(len(parts) > 1 and parts[1] == PLUGIN_FOLDER for _, parts in safe):
        defects.append(
            _defect(
                "the archive holds no plugin/ folder under its top folder",
                "the plugin is the folder plugin/, and nothing else of the repository is loaded",
                "add the plugin folder plugin/ to the repository at the commit",
            )
        )
    return defects


def _read_plugin_entries(
    zipped: zipfile.ZipFile, safe: list[tuple[ZipInfo, list[str]]]
) -> tuple[dict[str, bytes], list[str], list[ManifestDefect]]:
    files: dict[str, bytes] = {}
    nested: list[str] = []
    defects: list[ManifestDefect] = []
    total = 0
    for info, parts in safe:
        if len(parts) < 3 or parts[1] != PLUGIN_FOLDER:
            continue
        relative = parts[2:]
        if _is_skill_folder_entry(info, relative):
            continue
        if (
            info.filename.endswith("/")
            or _is_link(info)
            or (len(relative) > 1 and not _is_skill_file(relative))
        ):
            nested.append("/".join(relative))
            continue
        name = "/".join(relative)
        if name in files:
            defects.append(
                _defect(
                    f"the archive holds the file '{shown_name(name)}' twice",
                    "a file of the plugin has one entry",
                    "remove the duplicate entry from the repository",
                )
            )
            continue
        budget = min(FILE_LIMIT, TOTAL_LIMIT - total)
        if info.file_size > budget:
            defects.append(_size_defect(name, budget))
            continue
        try:
            data = zipped.read(info)
        except _UNREADABLE:
            defects.append(
                _defect(
                    f"the entry '{shown_name(name)}' cannot be read from the archive",
                    "a plugin file is read whole, and a damaged entry cannot be checked",
                    "publish the repository again so that the entry is written whole",
                )
            )
            continue
        if len(data) > budget:
            defects.append(_size_defect(name, budget))
            continue
        total += len(data)
        files[name] = data
    return files, nested, defects


def _is_skill_file(relative: list[str]) -> bool:
    """A file of the one nested shape a plugin may hold: skills/NAME/FILE."""
    return len(relative) == 3 and relative[0] == "skills"


def _is_skill_folder_entry(info: ZipInfo, relative: list[str]) -> bool:
    """The directory entry of skills/ or of skills/NAME/, which names a folder the files below it already imply."""
    return (
        info.filename.endswith("/")
        and not _is_link(info)
        and relative[0] == "skills"
        and len(relative) <= 2
    )


def _size_defect(name: str, budget: int) -> ManifestDefect:
    if budget == FILE_LIMIT:
        return _defect(
            f"the file '{shown_name(name)}' is larger than {FILE_LIMIT} bytes",
            "a plugin file is at most 1 MiB",
            "make the file smaller or split it, then publish the repository again",
        )
    return _defect(
        f"the plugin's files are larger than {TOTAL_LIMIT} bytes in total",
        "a plugin is at most 4 MiB in all",
        "remove files from plugin/ until the total is under 4 MiB",
    )


def _unsafe(name: str, parts: list[str]) -> bool:
    if name.startswith("/") or any(part in ("", ".", "..") for part in parts):
        return True
    return any(
        character in _UNSAFE_CHARACTERS or ord(character) < 32 or ord(character) == 127
        for character in name
    )


def _unsafe_defect(name: str) -> ManifestDefect:
    return _defect(
        f"the archive entry '{shown_name(name)}' has an unsafe name",
        "an entry that escapes the plugin folder, or a name a platform cannot carry, is refused before anything is written",
        "publish the repository without that entry name, then rerun the add",
    )


def _is_link(info: ZipInfo) -> bool:
    return stat.S_ISLNK((info.external_attr >> 16) & 0xFFFF)


def _defect(what: str, why: str, how: str) -> ManifestDefect:
    return ManifestDefect(what=what, why=why, how=how)


def _refused(*defects: ManifestDefect) -> RefusedArchive:
    return RefusedArchive(tuple(defects))
