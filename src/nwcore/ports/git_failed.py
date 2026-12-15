"""The reason one git read gave no answer: it could not start, it was stopped at its limit, or it exited with a code the caller does not allow."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GitFailed:
    """The reason git did not give an answer; the caller decides what it means for its own refusal."""

    reason: str
