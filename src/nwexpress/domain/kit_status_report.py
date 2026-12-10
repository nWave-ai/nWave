"""The report of `nwexpress kit status`: the lines the verb prints, in order, and the exit status the verb returns."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KitStatusReport:
    lines: tuple[str, ...]
    exit_status: int
