"""The declaration of one configuration key: its name, its check, its default, the tiers that may set it, and its policies.

Policies are data, declared by the mode that owns the key:
- outside_tiers: what a value set in a tier outside the key's tiers does: refuse it, or ignore it;
- non_object_parent: what a parent section that is not an object does to the key: refuse each key, refuse the
  section once, ignore it (opaque), or treat a null parent as absent and refuse any other non-object parent;
- parent_why: the WHY of the refusal of a non-object parent (base wording, where a mode keeps it).
A secret key is read only from the global tier, and the reader states its refusals without the value, whatever the tier or
the check; the reader enforces both from the flag.
The check receives the JSON value and returns Built or Refused; its refusal's how may contain {key} and {source}.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration.tiers import ALL_TIERS


if TYPE_CHECKING:
    from collections.abc import Callable


REFUSE = "refuse"
IGNORE = "ignore"
OUTSIDE_POLICIES = frozenset({REFUSE, IGNORE})

REFUSE_EACH = "refuse-each"
REFUSE_SECTION = "refuse-section"
IGNORE_PARENT = "ignore-parent"
ABSENT_IF_NULL = "absent-if-null"
PARENT_POLICIES = frozenset(
    {REFUSE_EACH, REFUSE_SECTION, IGNORE_PARENT, ABSENT_IF_NULL}
)


@dataclass(frozen=True)
class ConfigKey:
    name: str
    check: Callable[[object], object]
    default: object = None
    tiers: frozenset[str] = ALL_TIERS
    secret: bool = False
    outside_tiers: str = REFUSE
    non_object_parent: str = REFUSE_EACH
    parent_why: str = ""
    section: bool = False

    def __post_init__(self) -> None:
        segments = self.name.split(".") if isinstance(self.name, str) else []
        if not segments or any(not segment for segment in segments):
            raise ValueError(
                f"a configuration key needs dotted, non-empty segments, got {self.name!r}"
            )
        if not self.tiers or not self.tiers <= ALL_TIERS:
            raise ValueError(
                f"key {self.name} declares tiers outside scope, repository and global"
            )
        if self.outside_tiers not in OUTSIDE_POLICIES:
            raise ValueError(
                f"key {self.name} declares an unknown outside policy {self.outside_tiers!r}"
            )
        if self.non_object_parent not in PARENT_POLICIES:
            raise ValueError(
                f"key {self.name} declares an unknown parent policy {self.non_object_parent!r}"
            )

    @property
    def path(self) -> tuple[str, ...]:
        return tuple(self.name.split("."))
