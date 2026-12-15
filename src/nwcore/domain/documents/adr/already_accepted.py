from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AlreadyAccepted:
    path: str
