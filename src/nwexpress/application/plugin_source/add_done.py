"""The result of an add that installed and recorded the plugin: what the lock now holds for it, the approval it holds or none, and what the change was."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.add_change import AddChange
    from nwexpress.domain.plugin_source.approval import Approval
    from nwexpress.domain.plugin_source.archive_digest import ArchiveDigest
    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository
    from nwexpress.domain.plugin_source.tree_digest import TreeDigest
    from nwexpress.domain.plugin_version import PluginVersion


@dataclass(frozen=True)
class AddDone:
    repository: GithubRepository
    commit: CommitId
    name: PluginName
    version: PluginVersion
    change: AddChange
    archive_digest: ArchiveDigest
    tree_digest: TreeDigest
    approval: Approval | None
    skills_installed: tuple[str, ...] = ()
    skills_note: str | None = None
    skills_kept: tuple[str, ...] = ()
