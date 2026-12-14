"""The plugin remove command: reads NAME, removes the plugin and its skills, and prints what was removed and what was kept.

A name the lock does not name is refused with its WHAT, WHY and HOW before anything is deleted, naming the locked plugins or the
verb that adds one. A removal prints one line for the plugin, then the skill files deleted, then the skill files kept because
their sha256 differs from the receipt (edited since the install); it exits 0. A file the receipt does not name is never listed:
the removal does not look at it.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.remove_done import RemoveDone
from nwexpress.application.plugin_source.remove_plugin import remove_plugin
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.infrastructure.plugin_source.defect_line import defect_line


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwexpress.application.plugin_source.account_copies import AccountCopies
    from nwexpress.application.plugin_source.account_copy_reader import (
        AccountCopyReader,
    )
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore


USAGE = "nwave-ai plugin remove NAME"


def run_plugin_remove(
    args: Sequence[str],
    *,
    lock: LockStore,
    copies: AccountCopies,
    skills: HostSkills,
    reader: AccountCopyReader,
) -> int:
    if len(args) != 1:
        print(
            defect_line(
                ManifestDefect(
                    what=f"nwave-ai plugin remove takes one argument, the name of a locked plugin, and got {len(args)}",
                    why="a removal takes away one plugin, the one the name says",
                    how=f"run {USAGE}; nwave-ai plugin status lists the plugins the lock names",
                )
            ),
            file=sys.stderr,
        )
        return 1
    try:
        outcome = remove_plugin(args[0], lock, copies, skills, reader)
    except OSError as error:
        print(
            defect_line(
                ManifestDefect(
                    what=f"the plugin could not be removed: {error}",
                    why="the files of the skills go first and the lock entry after them, so a failed removal leaves the plugin locked",
                    how="remove the cause named in WHAT, then rerun the same nwave-ai plugin remove command",
                )
            ),
            file=sys.stderr,
        )
        return 1
    if isinstance(outcome, RemoveDone):
        _print_done(outcome)
        return 0
    for defect in outcome.defects:
        print(defect_line(defect), file=sys.stderr)
    return 1


def _print_done(done: RemoveDone) -> None:
    print(
        f"{done.name} removed: its lock entry and its account copy are gone"
        + (f"; {len(done.removed)} skill file(s) deleted" if done.removed else "")
    )
    for path in done.removed:
        print(f"  deleted {path}")
    for path in done.left:
        print(
            f"  left {path}: not deleted by this removal; it may be a staging file, a copy of a previous version kept by an install, a file that changed while the removal ran, or a file that was already gone; look at it, and delete it yourself if it is there"
        )
    for path in done.kept:
        print(
            f"  kept {path}: it changed since the install, so it is yours and was not deleted"
        )
