"""The user a process runs as, by its user id, as the reach rule of a folder reads it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessUser:
    uid: int
