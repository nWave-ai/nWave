"""One file of an output tree: its relative path, its permission bits and the SHA-256 of its bytes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TreeEntry:
    path: str
    mode: int
    sha256: str
