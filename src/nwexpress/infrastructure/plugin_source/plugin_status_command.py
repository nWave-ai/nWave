"""The plugin status command: shows, for each plugin the project's lock names, what the lock records and whether the account copy is the locked copy.

Each plugin is one block: its name and version, the repository, the commit, both digests, the approval (who and when, or not
approved), and the copy (admitted, changed with both tree digests, missing, or unreadable). A lock that names no plugin prints one
line saying so. The command reads the lock and the account folder and writes nothing. It takes no argument; a lock that does not
read is refused with its path, as every verb that reads the lock refuses it.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.plugin_status import plugin_status
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.copy_standing import CopyStanding
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.infrastructure.plugin_source.defect_line import defect_line


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwexpress.application.plugin_source.account_copy_reader import (
        AccountCopyReader,
    )
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore
    from nwexpress.application.plugin_source.plugin_standing import PluginStanding


USAGE = "nwave-ai plugin status"


def run_plugin_status(
    args: Sequence[str],
    *,
    lock: LockStore,
    copies: AccountCopyReader,
    skills: HostSkills,
) -> int:
    if args:
        print(
            defect_line(
                ManifestDefect(
                    what=f"nwave-ai plugin status takes no argument and got {len(args)}",
                    why="the status shows every plugin the project's lock names, so it needs no name",
                    how=f"run {USAGE}",
                )
            ),
            file=sys.stderr,
        )
        return 1
    standings = plugin_status(lock, copies, skills)
    if isinstance(standings, RefusedLock):
        for defect in standings.defects:
            print(defect_line(defect), file=sys.stderr)
        return 1
    if not standings:
        print("no plugin is locked for this project")
        return 0
    print("\n\n".join(_block(standing) for standing in standings))
    refusal = skills.refusal()
    if refusal is not None and any(standing.skills for standing in standings):
        print(f"\nthe state of the skills is unknown: {refusal}")
    return 0


def _block(standing: PluginStanding) -> str:
    return "\n".join(
        (
            *_head(standing),
            *(f"  skill {skill}: {state.value}" for skill, state in standing.skills),
        )
    )


def _head(standing: PluginStanding) -> tuple[str, ...]:
    entry = standing.entry
    return (
        f"{standing.name.value} {entry.version.value}",
        f"  repository: {entry.repository.reference}",
        f"  commit: {entry.commit.value}",
        f"  archive digest: {entry.archive_digest.value}",
        f"  tree digest: {entry.tree_digest.value}",
        f"  {_approval_line(standing)}",
        f"  {_copy_line(standing)}",
    )


def _approval_line(standing: PluginStanding) -> str:
    approval = standing.entry.approval
    if approval is None:
        return "approval: not approved"
    return f"approval: approved by {approval.by.value} at {approval.at.value}"


def _copy_line(standing: PluginStanding) -> str:
    copy = standing.copy
    if copy is CopyStanding.ADMITTED:
        return "copy: admitted, its files are the ones the lock records"
    if copy is CopyStanding.MISSING:
        return f"copy: missing, version {standing.entry.version.value} is not in the account folder"
    if copy is CopyStanding.UNREADABLE:
        return "copy: unreadable, the folder of the copy cannot be read"
    return (
        f"copy: changed, its files digest to {standing.copy_digest.value if standing.copy_digest else 'nothing'} "
        f"and the lock records {standing.entry.tree_digest.value}"
    )
