"""The admission of a copy a project's lock names: its files must digest to the tree digest the lock records, or it is not loaded.

The loader reads the files of the account copy and asks this rule before it admits the copy; the rule is pure, so the same files
and the same entry give the same verdict. A copy that differs from its lock (changed after the add, or left by an interrupted
add of other bytes) is refused with what, why and how, and nothing is loaded from it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.approving_command import approving_command
from nwexpress.domain.plugin_source.tree_digest import tree_digest_of


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.lock_entry import LockEntry


def copy_digest_matches(entry: LockEntry, files: Mapping[str, bytes]) -> bool:
    """Whether the files of a copy digest to the tree digest the lock records."""
    return tree_digest_of(files) == entry.tree_digest


def approval_defect(name: PluginName, entry: LockEntry) -> ManifestDefect | None:
    """The defect of an entry that no person approved, or None when it holds an approval."""
    if entry.approval is not None:
        return None
    return ManifestDefect(
        what=(
            f"the plugin {name.value} version {entry.version.value} from {entry.repository.reference} at {entry.commit.value} "
            "is not approved"
        ),
        why="a plugin from outside is used only after a named person approves its commit and archive digest, so its flows are not offered",
        how=(
            "after you compare the digest with the one the author published, run "
            f"{approving_command(entry.repository, entry.commit, entry.archive_digest)}"
        ),
    )


def copy_defect(
    name: PluginName, entry: LockEntry, files: Mapping[str, bytes]
) -> ManifestDefect | None:
    """The defect of a copy whose files do not digest to the lock's tree digest, or None when they do."""
    if copy_digest_matches(entry, files):
        return None
    digest = tree_digest_of(files)
    return ManifestDefect(
        what=(
            f"the copy of the plugin {name.value} version {entry.version.value} does not match the lock: its files "
            f"digest to {digest.value}, and the lock records {entry.tree_digest.value}"
        ),
        why="a project loads only the bytes its lock records, so a copy that differs was changed after it was added",
        how=(
            f"rerun nwave-ai plugin add {entry.repository.reference} {entry.commit.value} to install the copy the lock "
            "records again"
        ),
    )
