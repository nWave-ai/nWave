"""What the status view shows for one locked plugin: its lock entry, the standing of its copy, the tree digest the copy has, and the state of each skill it put in the host."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.copy_standing import CopyStanding
    from nwexpress.domain.plugin_source.host_skill_state import HostSkillState
    from nwexpress.domain.plugin_source.lock_entry import LockEntry
    from nwexpress.domain.plugin_source.tree_digest import TreeDigest


@dataclass(frozen=True)
class PluginStanding:
    name: PluginName
    entry: LockEntry
    copy: CopyStanding
    copy_digest: TreeDigest | None
    skills: tuple[tuple[str, HostSkillState], ...] = ()
