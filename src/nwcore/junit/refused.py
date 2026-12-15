"""A RED that is refused: its kind, the mapped names it concerns and the short cause the report gives, if any."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Refused:
    kind: str
    names: tuple[str, ...]
    cause: str
