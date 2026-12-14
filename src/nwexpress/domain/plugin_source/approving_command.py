"""The command that approves a plugin entry, as it is printed in every message that asks a person to approve.

One owner of the text, so the add, the refusal of a changed archive and the load of an unapproved plugin print the same command,
and the oracle runs that one text.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.archive_digest import ArchiveDigest
    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository


def approving_command(
    repository: GithubRepository, commit: CommitId, digest: ArchiveDigest
) -> str:
    return (
        f"nwave-ai plugin add {repository.reference} {commit.value} "
        f"--digest {digest.value} --by <NAME>"
    )
