"""The limit keys a workflow may read, and the catalog section each one belongs to.

A key names one value of limits.json: review.max_rounds is in the review section, examine.level in the examine section.
The values stay in the catalog file; this module reads none of them.
"""

from __future__ import annotations


class LimitKeys:
    """The two keys of the catalog, each paired with the section of limits.json that holds its value."""

    _SECTIONS = (("review.max_rounds", "review"), ("examine.level", "examine"))

    @classmethod
    def names(cls) -> frozenset[str]:
        return frozenset(key for key, _section in cls._SECTIONS)

    @classmethod
    def section_of(cls, key: str) -> str | None:
        return next((section for name, section in cls._SECTIONS if name == key), None)
