"""The change cannot be proven to fix the form findings and nothing else: one reason per file or cited line that defeats the
proof. Default is refusal, so the old path (a new review round) applies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.file_reason import FileReason


@dataclass(frozen=True)
class NotFormFixOnly:
    reasons: tuple[FileReason, ...]
