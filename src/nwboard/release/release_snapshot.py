"""ReleaseSnapshot: the release view of one read, from the published tags and the integrated cards."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwboard.release.published_tag import PublishedTag
    from nwboard.release.release_view import ReleaseView


@dataclass(frozen=True)
class ReleaseSnapshot:
    """The last two published tags, the commits since the last one, each integrated card's view, and the tag that
    released each card that is in Done or history. A snapshot is read once and never changed."""

    latest: PublishedTag | None
    previous: PublishedTag | None
    commits: int | None
    views: Mapping[str, ReleaseView]
    released_by: Mapping[str, PublishedTag]

    def count(self, view: ReleaseView) -> int:
        return sum(1 for value in self.views.values() if value == view)
