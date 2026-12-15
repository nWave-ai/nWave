"""The packet lines about the request: the request as amended, the test changes it declares, and the test changes of the
candidate that lie outside them.

Pure: the request text and the changed paths are given by the caller. A change that cannot be read is said so, never listed
as none, so a reviewer never takes an unreadable change for an empty one.
"""

from __future__ import annotations

from nwexpress.domain.declared_test_changes import DeclaredTestChanges
from nwexpress.domain.request_document import RequestDocument
from nwexpress.domain.request_sections import NOT_GIVEN


OWNER_DECISIONS = "## Owner decisions"
AMENDED = "request as amended: the owner decisions below are part of the request, and each row is judged against it"
JUDGE = (
    "the reviewer judges the rows that ask about rewritten tests, changed oracle or supports, and tool-written files against "
    "the test changes outside the declaration only; a change outside it is a no"
)


def request_lines(
    request_text: str | None, changed: tuple[str, ...] | None
) -> tuple[str, ...]:
    text = request_text or ""
    return (*_amended(text), *_declared(text, changed), JUDGE)


def _amended(text: str) -> tuple[str, ...]:
    decisions = tuple(
        line.strip()
        for line in RequestDocument.section(text, OWNER_DECISIONS)
        if line.strip() and line.strip() != NOT_GIVEN
    )
    if not decisions:
        return (AMENDED, "owner decisions: none given")
    return (AMENDED, *(f"owner decision: {decision}" for decision in decisions))


def _declared(text: str, changed: tuple[str, ...] | None) -> tuple[str, ...]:
    declared = DeclaredTestChanges.of(text)
    listed = tuple(
        f"declared test change: {entry.glob} ({entry.kind}: {entry.reason})"
        for entry in declared.entries
    ) or ("declared test changes: none",)
    if changed is None:
        outside = "test changes outside the declaration: not verified, the change cannot be read"
    else:
        paths = declared.outside(DeclaredTestChanges.test_paths(changed))
        outside = f"test changes outside the declaration: {', '.join(paths) or 'none'}"
    return (*listed, outside)
