"""The outcome of one git read a tool makes that git answered: an exit code its caller accepts, and its standard output."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GitAnswer:
    """The exit code and the standard output of a run git finished with a code the caller allowed."""

    code: int
    stdout: bytes
