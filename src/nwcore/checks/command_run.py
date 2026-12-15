"""The observed result of one command run: its argv, exit code, duration, output, and the problem or the time bound that stopped it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandRun:
    argv: tuple[str, ...]
    exit_code: int | None
    duration_s: float
    output: str
    problem: str | None = None
    timed_out_after: int | None = None
