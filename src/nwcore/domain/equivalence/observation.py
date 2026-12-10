"""What one run showed: exit code, the exception it raised (if any), standard output and error, and the output tree."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.equivalence.tree_entry import TreeEntry


@dataclass(frozen=True)
class Observation:
    exit_code: int
    raised: str | None
    stdout: str
    stderr: str
    tree: tuple[TreeEntry, ...]
