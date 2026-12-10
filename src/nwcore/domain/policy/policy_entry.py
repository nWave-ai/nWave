"""One named table of the policy file: its kind, its name and its contents."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyEntry:
    """One named table: its kind (member or role), its name and its contents."""

    kind: str
    name: str
    table: object

    @property
    def path(self):
        return f"{self.kind}.{self.name}"
