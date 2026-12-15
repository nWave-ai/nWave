"""The evidence a review judges: the commit it reads, the uncommitted paths beside it, and the approved bytes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class ReviewEvidence:
    commit: str
    dirty: tuple[str, ...]
    content: str | None = None
    approval: Mapping | None = None
