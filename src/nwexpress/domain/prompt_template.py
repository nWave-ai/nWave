"""The decision of which shipped template the prompt renders, on plain values: the name the caller gave or the default,
the names the shipped schemas can use, and whether the name was retired. Reads happen in the infrastructure adapter.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal


if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True)
class TemplateChoice:
    """`usable` carries the name to render; `retired` and `unknown` carry the name refused."""

    outcome: Literal["usable", "retired", "unknown"]
    name: str


def choose_template(name: str, listed: Sequence[str], retired: bool) -> TemplateChoice:
    if name in listed:
        return TemplateChoice("usable", name)
    return TemplateChoice("retired" if retired else "unknown", name)
