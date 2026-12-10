"""Conventional commit types, and the types a release is cut from.

Pure values only. Which type a tool gives its own commits is that tool's policy and stays with the tool.
"""

from __future__ import annotations

from enum import Enum


class CommitType(str, Enum):
    Feature = "feat"
    Fix = "fix"
    Docs = "docs"
    Style = "style"
    Refactor = "refactor"
    Performance = "perf"
    Test = "test"
    Build = "build"
    CI = "ci"
    Chore = "chore"
    Revert = "revert"


RELEASE_TYPES = frozenset(
    (CommitType.Feature, CommitType.Fix, CommitType.Performance, CommitType.Refactor)
)
