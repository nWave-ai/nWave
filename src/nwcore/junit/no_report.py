"""A command that wrote no report at its declared path."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NoReport:
    pass
