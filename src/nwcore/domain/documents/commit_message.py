"""The conventional commit message: `type(scope): description`, then a blank line and the body when one is given."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.commit_types import CommitType


def commit_message(
    kind: CommitType, description: str, scope: str | None, body: str | None
) -> str:
    subject = (
        kind.value + (f"({scope})" if scope is not None else "") + ": " + description
    )
    return subject + ("\n\n" + body if body is not None else "")
