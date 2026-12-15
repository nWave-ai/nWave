"""The removal of one plugin the project's lock names: delete its skill files, then its receipt, its lock entry and its account copy.

The refusal of a name the lock does not name is decided before any effect. The effects run in an order that a crash can only
leave as a plugin still locked (the same removal run again finishes it): the skill files and the receipt first, then the lock
entry, then the account copy. A skill file that changed since the install, or that the receipt does not name, is never deleted.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.plugin_status import declared_skills
from nwexpress.application.plugin_source.remove_done import RemoveDone
from nwexpress.application.plugin_source.remove_refused import RemoveRefused
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_name import PluginName, is_plugin_name
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.domain.plugin_source.skill_removal_plan import SkillRemovalPlan


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.account_copies import AccountCopies
    from nwexpress.application.plugin_source.account_copy_reader import (
        AccountCopyReader,
    )
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore


def remove_plugin(
    name: str,
    lock: LockStore,
    copies: AccountCopies,
    skills: HostSkills,
    reader: AccountCopyReader,
) -> RemoveDone | RemoveRefused:
    current = lock.read()
    if isinstance(current, RefusedLock):
        return RemoveRefused(current.defects)
    plugin = PluginName(name) if is_plugin_name(name) else None
    entry = current.entry_for(plugin) if plugin is not None else None
    if plugin is None or entry is None:
        return RemoveRefused(
            (_not_locked(name, [n.value for n, _ in current.entries]),)
        )
    refusal = skills.refusal()
    copy = reader.read(plugin, entry.version)
    if refusal is not None and (not isinstance(copy, Mapping) or declared_skills(copy)):
        return RemoveRefused(
            (
                ManifestDefect(
                    what=refusal,
                    why="the plugin carries skills, or its copy cannot be read to tell, and the skills are written below the Claude Code folder, which a relative path does not name; the removal cannot tell which files are the plugin's, so nothing was removed",
                    how="set CLAUDE_CONFIG_DIR to an absolute path, or unset it to use .claude in your home, then run the same nwave-ai plugin remove command again",
                ),
            )
        )
    receipt = skills.receipt_of(name)
    removed: tuple[str, ...] = ()
    kept: tuple[str, ...] = ()
    left: tuple[str, ...] = ()
    if receipt is not None:
        plan = SkillRemovalPlan.decide(
            receipt, skills.found(tuple(path for path, _ in receipt.files))
        )
        left = skills.remove(name, plan.delete)
        removed = tuple(path for path in plan.delete if path not in left)
        kept = plan.keep_changed
    lock.write(current.without_entry(plugin))
    copies.remove(plugin, entry.version)
    return RemoveDone(name=name, removed=removed, kept=kept, left=left)


def _not_locked(name: str, locked: list[str]) -> ManifestDefect:
    if locked:
        return ManifestDefect(
            what=f"the lock does not name a plugin '{name}'",
            why="only a plugin the project's lock names can be removed",
            how=f"remove one of the plugins the lock names ({', '.join(locked)}), for example nwave-ai plugin remove {locked[0]}",
        )
    return ManifestDefect(
        what=f"no plugin named '{name}' is locked, and the lock of this project names none",
        why="only a plugin the project's lock names can be removed",
        how="add the plugin first with nwave-ai plugin add REPOSITORY COMMIT, with the full 40-character commit",
    )
