"""The reason one file could not be read: a missing path, a directory or a permission refusal. A value, never an exception."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileUnavailable:
    reason: str
