"""A place a form finding cites: a repository path and a positive line, read from a PATH:LINE locator."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.review.locator_format import locator_path


@dataclass(frozen=True)
class FormFixSite:
    path: str
    line: int

    @classmethod
    def of(cls, locator: str | None) -> FormFixSite | None:
        """The site a PATH:LINE locator names; None when the locator is an id, blank or malformed, which names no line."""
        path = locator_path(locator)
        if path is None or locator is None:
            return None
        return cls(path, int(locator.rsplit(":", 1)[1]))
