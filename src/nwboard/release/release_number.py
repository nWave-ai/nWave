"""ReleaseNumber: a phase or epic that names a release, and the rules that keep one out of a card."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final


_RELEASE_NUMBER: Final = re.compile(
    r"(?:release\s*|post-)?v?\d+(?:\.\d+)*", re.IGNORECASE
)


@dataclass(frozen=True)
class ReleaseNumber:
    """A version token with an optional Release or post- word in front. A theme such as Delivery is not one.

    Built only by parse, which returns None for a value that names no release, so an instance always names one."""

    text: str

    def __post_init__(self) -> None:
        if _RELEASE_NUMBER.fullmatch(self.text) is None:
            raise ValueError(f"not a release number: {self.text!r}")

    @classmethod
    def parse(cls, value: str | None) -> ReleaseNumber | None:
        text = (value or "").strip()
        if not text or _RELEASE_NUMBER.fullmatch(text) is None:
            return None
        return cls(text)


def theme_phase(value: str | None) -> str | None:
    """The phase as a theme: the value itself, or None when it names a release. Blank is None."""
    text = (value or "").strip()
    if not text or ReleaseNumber.parse(text) is not None:
        return None
    return text


def refusal_for(field: str, value: str) -> tuple[str, str, str] | None:
    """None when the value may be stored as the field; otherwise its refusal as (what, why, how)."""
    if ReleaseNumber.parse(value) is None:
        return None
    return (
        f"the {field} {value!r} is a release number and is not stored as a {field}",
        "a release is a derived view of the board, not a phase or an epic: a card integrated but not yet "
        "released is in the release candidate, and a release that is published is in Done",
        f"name the {field} for the theme of the work, such as Delivery, or leave it out",
    )
