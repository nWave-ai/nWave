"""A file of the candidate that a command names under the candidate root, and whether the trunk-tip export holds it there."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateFile:
    path: str
    in_export: bool
