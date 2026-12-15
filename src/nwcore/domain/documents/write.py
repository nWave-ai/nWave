from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Write:
    path: str
    data: bytes
