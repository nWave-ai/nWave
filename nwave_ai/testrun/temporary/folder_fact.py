"""A RAM temporary folder that carries a marker, as the sweep reads it: its name and the process that owns it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FolderFact:
    name: str
    owner_pid: int
