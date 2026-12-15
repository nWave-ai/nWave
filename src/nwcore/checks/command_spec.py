"""One declared command as the pair runs it: its name, argv, expected exit, time bound, and the report it writes, if any."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandSpec:
    name: str
    argv: tuple[str, ...]
    expect: str | None
    bound: int
    report: str | None = None
