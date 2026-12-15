"""Placement: one integrated card's view, and for Done or history the published tag that released it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwboard.release.release_view import ReleaseView


if TYPE_CHECKING:
    from nwboard.release.published_tag import PublishedTag


_RELEASED_VIEWS = frozenset({ReleaseView.DONE, ReleaseView.HISTORY})


@dataclass(frozen=True)
class Placement:
    """A view and the tag behind it. A view of Done or history always has a tag, and no other view has one.

    Built by the constructors below; a placement that breaks that rule cannot be made."""

    view: ReleaseView
    tag: PublishedTag | None

    def __post_init__(self) -> None:
        if (self.view in _RELEASED_VIEWS) != (self.tag is not None):
            raise ValueError(
                f"a {self.view} placement holds a released tag only when it is released"
            )

    @classmethod
    def could_not_verify(cls) -> Placement:
        """No integration commit, or git cannot check the commit: the card is in neither view of a release."""
        return cls(ReleaseView.COULD_NOT_VERIFY, None)

    @classmethod
    def not_released(cls) -> Placement:
        """The commit is in no published tag: the card is in the release candidate."""
        return cls(ReleaseView.CANDIDATE, None)

    @classmethod
    def in_tag(cls, first: PublishedTag, latest: PublishedTag) -> Placement:
        """The commit first appears in the tag `first`: Done when that is the latest tag, history otherwise."""
        view = ReleaseView.DONE if first == latest else ReleaseView.HISTORY
        return cls(view, first)
