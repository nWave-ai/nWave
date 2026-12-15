"""One subject a rule table is run over: the scope and member it belongs to, and the named facts its predicates read."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class RuleSubject:
    scope: str
    member: str
    facts: Mapping[str, object]
