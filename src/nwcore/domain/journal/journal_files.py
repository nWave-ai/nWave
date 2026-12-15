"""The two files of one journal, given by the caller: the journal file and its lock file."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class JournalFiles:
    journal: Path
    lock: Path
