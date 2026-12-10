"""A printed field: its whole text and, for a list filter, the items it prints."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Printed:
    whole: str
    items: tuple[str, ...] | None = None
