"""The GitHub repository a plugin is added from: owner/name, as the request names it.

The owner is 1 to 39 letters, digits and hyphens, neither starting nor ending with a hyphen. The name is 1 to 100 letters, digits,
dots, underscores and hyphens, and is neither . nor .. A reader decides the text first, and the constructor refuses any other
value as a second line of defence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")


def is_github_repository(text: str) -> bool:
    owner, separator, name = text.partition("/")
    return (
        separator == "/"
        and _OWNER.fullmatch(owner) is not None
        and _NAME.fullmatch(name) is not None
        and name not in (".", "..")
    )


@dataclass(frozen=True)
class GithubRepository:
    owner: str
    name: str

    def __post_init__(self) -> None:
        if not is_github_repository(f"{self.owner}/{self.name}"):
            raise ValueError(f"not a GitHub repository: {self.owner!r}/{self.name!r}")

    @property
    def reference(self) -> str:
        return f"{self.owner}/{self.name}"


def github_repository_of(text: str) -> GithubRepository | None:
    if not is_github_repository(text):
        return None
    owner, _, name = text.partition("/")
    return GithubRepository(owner, name)
