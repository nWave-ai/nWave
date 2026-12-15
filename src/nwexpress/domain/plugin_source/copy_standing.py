"""The standing of a locked plugin's account copy against its lock entry: the copy the lock names, a changed one, a missing one, or one that cannot be read.

Pure: the files of the copy come in as a value (the files by name, None for no folder, or the defect of an unreadable folder), and the
verdict is the digest comparison copy_admission already owns, so the status view and the loader never judge a copy two ways.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.copy_admission import copy_digest_matches


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_source.lock_entry import LockEntry


class CopyStanding(StrEnum):
    ADMITTED = "admitted"
    CHANGED = "changed"
    MISSING = "missing"
    UNREADABLE = "unreadable"


def copy_standing(
    entry: LockEntry, copy: Mapping[str, bytes] | ManifestDefect | None
) -> CopyStanding:
    if copy is None:
        return CopyStanding.MISSING
    if isinstance(copy, ManifestDefect):
        return CopyStanding.UNREADABLE
    if copy_digest_matches(entry, copy):
        return CopyStanding.ADMITTED
    return CopyStanding.CHANGED
