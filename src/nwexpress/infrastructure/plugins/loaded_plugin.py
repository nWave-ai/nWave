"""A plugin a project loads: read from its account copy, named by its lock entry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.manifest_defect import ManifestDefect


@dataclass(frozen=True)
class LoadedPlugin:
    """A plugin read from its copy in use; awaiting holds the reason it is not usable yet (not approved), and None when it is usable."""

    name: str
    version: str
    folder: Path
    flows: tuple[str, ...]
    awaiting: ManifestDefect | None = None
