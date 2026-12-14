"""A removal that the use case refuses before any effect: every defect, each with what, why and how."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class RemoveRefused:
    defects: tuple[ManifestDefect, ...]
