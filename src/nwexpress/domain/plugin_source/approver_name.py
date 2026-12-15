"""The name of the person who approves a plugin: one to 100 characters on one line, with no control character.

The name is typed on a command line and kept in the lock beside the digest it approves, so the value refuses at construction a
name that is empty, longer than the limit, or holds a character that breaks a line or controls a terminal. A reader decides with
approver_name_of before it builds the value; the lock reader and the flag reader both go through it.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass


MAX_APPROVER_NAME_LENGTH = 100
_REFUSED_CATEGORIES = frozenset({"Cc", "Zl", "Zp"})


def _is_approver_name(text: str) -> bool:
    return 1 <= len(text) <= MAX_APPROVER_NAME_LENGTH and not any(
        unicodedata.category(char) in _REFUSED_CATEGORIES for char in text
    )


@dataclass(frozen=True)
class ApproverName:
    value: str

    def __post_init__(self) -> None:
        if not _is_approver_name(self.value):
            raise ValueError(f"not an approver name: {self.value!r}")


def approver_name_of(text: str) -> ApproverName | None:
    return ApproverName(text) if _is_approver_name(text) else None
