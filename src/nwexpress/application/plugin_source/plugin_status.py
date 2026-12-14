"""The status of the plugins a project's lock names: for each, the lock entry and whether the account copy is the copy the lock names.

Read-only: the use case takes the read side of the lock and of the copies and has no way to write either.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.plugin_standing import PluginStanding
from nwexpress.domain.accepted_manifest import AcceptedManifest
from nwexpress.domain.plugin_manifest import read_manifest
from nwexpress.domain.plugin_source.copy_standing import copy_standing
from nwexpress.domain.plugin_source.host_skill_state import HostSkillState
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.domain.plugin_source.skill_states import skill_states
from nwexpress.domain.plugin_source.tree_digest import tree_digest_of


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.account_copy_reader import (
        AccountCopyReader,
    )
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore
    from nwexpress.domain.manifest_defect import ManifestDefect
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.lock_entry import LockEntry
    from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt


def plugin_status(
    lock: LockStore, copies: AccountCopyReader, skills: HostSkills
) -> tuple[PluginStanding, ...] | RefusedLock:
    current = lock.read()
    if isinstance(current, RefusedLock):
        return current
    return tuple(
        _standing(name, entry, copies.read(name, entry.version), skills)
        for name, entry in current.entries
    )


def _standing(
    name: PluginName,
    entry: LockEntry,
    copy: Mapping[str, bytes] | ManifestDefect | None,
    skills: HostSkills,
) -> PluginStanding:
    receipt = skills.receipt_of(name.value)
    return PluginStanding(
        skills=_skill_standing(receipt, copy, skills),
        name=name,
        entry=entry,
        copy=copy_standing(entry, copy),
        copy_digest=tree_digest_of(copy) if isinstance(copy, Mapping) else None,
    )


def _skill_standing(
    receipt: SkillReceipt | None,
    copy: Mapping[str, bytes] | ManifestDefect | None,
    skills: HostSkills,
) -> tuple[tuple[str, HostSkillState], ...]:
    """The state of each skill the receipt names, and as missing each skill the locked copy declares that the host holds no receipt for."""
    held = (
        skill_states(receipt, skills.found(tuple(path for path, _ in receipt.files)))
        if receipt is not None
        else ()
    )
    declared = declared_skills(copy)
    if skills.refusal() is not None:
        return tuple(sorted((skill, HostSkillState.UNKNOWN) for skill in declared))
    named = {skill for skill, _ in held}
    return tuple(
        sorted(
            held
            + tuple(
                (skill, HostSkillState.MISSING)
                for skill in declared
                if skill not in named
            )
        )
    )


def declared_skills(
    copy: Mapping[str, bytes] | ManifestDefect | None,
) -> tuple[str, ...]:
    if not isinstance(copy, Mapping) or "plugin.toml" not in copy:
        return ()
    reading = read_manifest(copy["plugin.toml"])
    return reading.manifest.skills if isinstance(reading, AcceptedManifest) else ()
