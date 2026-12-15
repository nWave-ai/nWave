"""The record view of a mode that declares no size, no pause and no review log: the view the workspace records through."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NoSizeView:
    size: None = None
    interactive: bool = False

    def answers(self) -> tuple[()]:
        return ()

    def review(self) -> None:
        return None

    def reopened(self, after: object, log: object) -> frozenset[str]:
        return frozenset()
