"""A lock file that does not read as a lock of this version: every defect of it, each with what, why and how."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class RefusedLock:
    defects: tuple[ManifestDefect, ...]
