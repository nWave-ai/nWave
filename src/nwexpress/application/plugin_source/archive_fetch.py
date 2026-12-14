"""The driven port that fetches the archive of one commit of a repository: the zip bytes, or the reason no archive came.

The adapter owns the network and maps every host answer to a failure kind; the application sees no transport exception.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.fetch_refused import FetchRefused
    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository


class ArchiveFetch(Protocol):
    def fetch(
        self, repository: GithubRepository, commit: CommitId
    ) -> bytes | FetchRefused: ...
