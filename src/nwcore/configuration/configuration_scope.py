"""The scope of one read: the feature or epic whose configuration file is the scope tier."""

from __future__ import annotations

from dataclasses import dataclass


SCOPE_DIRECTORIES = {"feature": "features", "epic": "epics"}


@dataclass(frozen=True)
class ConfigurationScope:
    kind: str
    id: str

    def __post_init__(self) -> None:
        if self.kind not in SCOPE_DIRECTORIES:
            raise ValueError(f"a scope is a feature or an epic, got {self.kind!r}")
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("a scope needs a non-empty identifier")

    @property
    def directory(self) -> str:
        return SCOPE_DIRECTORIES[self.kind]
