"""The bytes of one file that was read: a value, equal when its bytes agree."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileContent:
    data: bytes
