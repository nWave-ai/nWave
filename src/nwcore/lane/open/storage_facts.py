"""What the volume of a new folder is, read before any write: the checkout the folder belongs to (None when the caller admits a
folder that no checkout owns), the existing folder that holds the new one, the mount that holds that folder and the verdict
of the mount under the policy. The free bytes are not here: they are read only when the decision reaches the space check."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.mount import Mount
    from nwcore.domain.storage.verdict import FileSystemVerdict


@dataclass(frozen=True)
class StorageFacts:
    checkout: Path | None
    target: Path
    probe: Path
    mount: Mount | None
    verdict: FileSystemVerdict
