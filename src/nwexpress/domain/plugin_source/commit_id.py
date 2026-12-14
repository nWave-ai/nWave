"""The commit an archive is fetched at: exactly 40 hexadecimal characters, folded to lower case.

Only a full commit is immutable: a branch, a tag or a short hash can move, so each of them is refused before any fetch.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_COMMIT = re.compile(r"[0-9a-f]{40}")


def is_commit_id(text: str) -> bool:
    return _COMMIT.fullmatch(text.lower()) is not None


@dataclass(frozen=True)
class CommitId:
    value: str

    def __post_init__(self) -> None:
        if _COMMIT.fullmatch(self.value) is None:
            raise ValueError(f"not a full commit: {self.value!r}")


def commit_id_of(text: str) -> CommitId | None:
    return CommitId(text.lower()) if is_commit_id(text) else None
