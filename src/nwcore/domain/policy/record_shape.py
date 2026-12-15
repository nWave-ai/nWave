"""The record shape a policy is checked against: each member's verb flag and list flag."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class RecordShape:
    """Each member's flags: whether it takes a recording verb, and whether it is a list of records."""

    members: Mapping[str, tuple[bool, bool]]

    def takes_verb(self, name):
        return self.members[name][0]

    def is_record_array(self, name):
        return self.members[name][1]
