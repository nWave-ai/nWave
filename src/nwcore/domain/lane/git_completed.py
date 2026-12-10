"""The outcome of one git run the lane reads: its exit code, and its standard output and error as bytes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GitCompleted:
    returncode: int
    stdout: bytes
    stderr: bytes
