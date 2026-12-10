"""The kinds of path a commit stages, and the rule that picks the type of a nwdes commit.

The commit type vocabulary is nwcore's (nwcore.domain.documents.commit_types); this module is the policy over it.
The commit rule (commits) and the command help and role bundles (grammar, prompts) read the one policy here, so the
type a record commit takes is stated once.
"""

from __future__ import annotations

from enum import Enum

from nwcore.domain.documents.commit_types import CommitType


class PathKind(str, Enum):
    """What one selected path is for the commit type rule."""

    Record = "record"
    Document = "document"
    Test = "test"
    Code = "code"


RECORD_TYPE = CommitType.Chore
DOCUMENT_TYPE = CommitType.Docs


def picked_type(kinds: frozenset[PathKind]) -> CommitType | None:
    """The type nwdes picks for a selection of run records and rendered documents; None when it stages product code or tests."""
    if not kinds or not kinds <= {PathKind.Record, PathKind.Document}:
        return None
    return DOCUMENT_TYPE if kinds == {PathKind.Document} else RECORD_TYPE
