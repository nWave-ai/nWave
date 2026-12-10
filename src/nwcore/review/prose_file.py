"""One changed file the decision proved to hold prose only, with the kind of proof."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.prose_kind import ProseKind


@dataclass(frozen=True)
class ProseFile:
    path: str
    kind: ProseKind
