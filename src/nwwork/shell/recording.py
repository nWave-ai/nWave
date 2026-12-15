"""One decided write: the record file and its document, or nothing to write, and the line to print."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Recording:
    path: Path | None
    document: dict[str, object] | None
    message: str
