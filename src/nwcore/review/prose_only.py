"""The change is prose only: every changed file was proven to be form, each with the kind of its proof."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.prose_file import ProseFile


@dataclass(frozen=True)
class ProseOnly:
    files: tuple[ProseFile, ...]
