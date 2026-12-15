"""Why one file, or the history between two candidates, cannot be proven to hold prose only: the subject (a path, or the
word that names the history) and the reason, worded so the executor knows what makes the change a new review round."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileReason:
    subject: str
    reason: str
