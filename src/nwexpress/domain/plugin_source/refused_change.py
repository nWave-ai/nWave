"""An add that the decision table refuses: every defect of it, each with what, why and how. A refused add has run no effect."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class RefusedChange:
    defects: tuple[ManifestDefect, ...]
