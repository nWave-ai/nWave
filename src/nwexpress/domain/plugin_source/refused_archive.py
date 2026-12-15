"""An archive that is not a plugin archive: every defect of it at once, each with what, why and how. Nothing is written for it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class RefusedArchive:
    defects: tuple[ManifestDefect, ...]
