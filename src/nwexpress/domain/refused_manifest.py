"""The refused reading of a plugin manifest: every defect that refuses it, each with what, why and how."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class RefusedManifest:
    defects: tuple[ManifestDefect, ...]
