"""The lock entry of one plugin: where it was fetched from, the commit, the version, both digests, and the approval if there is one.

An entry without an approval is not approved: no flag stands beside it. The loader uses a plugin only when its entry has an
approval; an entry written before approvals existed reads as not approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.approval import Approval
    from nwexpress.domain.plugin_source.archive_digest import ArchiveDigest
    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository
    from nwexpress.domain.plugin_source.tree_digest import TreeDigest
    from nwexpress.domain.plugin_version import PluginVersion


@dataclass(frozen=True)
class LockEntry:
    repository: GithubRepository
    commit: CommitId
    version: PluginVersion
    archive_digest: ArchiveDigest
    tree_digest: TreeDigest
    approval: Approval | None = None

    def holds_same_bytes_as(self, other: LockEntry) -> bool:
        """Whether the two entries name one repository, one commit and one archive: the same fetched zip."""
        return (
            self.repository == other.repository
            and self.commit == other.commit
            and self.archive_digest == other.archive_digest
        )

    def same_pin_as(self, other: LockEntry) -> bool:
        """Whether the two entries name one repository and one commit, whatever archive the host served for it."""
        return self.repository == other.repository and self.commit == other.commit
