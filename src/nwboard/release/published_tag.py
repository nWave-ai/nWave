"""PublishedTag: a release tag, v followed by major, minor and patch numbers and nothing after."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final


if TYPE_CHECKING:
    from collections.abc import Sequence


_TAG: Final = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


@dataclass(frozen=True, order=True)
class PublishedTag:
    """A published release. Ordered by version, so the last tag of a sorted sequence is the latest release."""

    version: tuple[int, int, int]
    name: str

    def __post_init__(self) -> None:
        match = _TAG.fullmatch(self.name)
        if match is None or tuple(int(part) for part in match.groups()) != self.version:
            raise ValueError(f"not a published release tag: {self.name!r}")

    @classmethod
    def parse(cls, name: str) -> PublishedTag | None:
        """The tag a name denotes, or None: a release candidate, a dev tag or any other name is not published."""
        match = _TAG.fullmatch(name)
        if match is None:
            return None
        return cls(tuple(int(part) for part in match.groups()), name)

    @classmethod
    def among(cls, names: Sequence[str]) -> tuple[PublishedTag, ...]:
        """The published releases among the tag names, oldest first."""
        return tuple(
            sorted(tag for name in names if (tag := cls.parse(name)) is not None)
        )
