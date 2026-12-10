"""The change cannot be proven to be prose only: one reason per file (or per fact of the history) that defeats the proof.

Default is refusal: a file the decision cannot read, parse or classify is a reason here, so the old path (a new review
round) applies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.file_reason import FileReason


@dataclass(frozen=True)
class NotProseOnly:
    reasons: tuple[FileReason, ...]
