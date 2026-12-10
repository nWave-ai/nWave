"""The closed predicate vocabulary: each name a precondition or rule row may use, with the function that decides it.

A predicate enters the vocabulary with its second user (ADR-CORE-002 S2 and S5; owner rule: a new predicate needs two users).
The users of each name, at the commit that added it:
- present: the admission table of the first flow, and the resolution, design coverage and missing expectation set rules.
- equals: the admission table of the first flow (delivery root and examine binding).
- exclusive: analysis exclusivity and slice exclusivity rules of the design record.
- any_present: target coverage and slice coverage rules of the design record.
- member_has_row: promise coverage, expectation without verdict, verdict without expectation and dangling citation rules.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.flow.predicates import (
    any_present,
    equals,
    exclusive,
    member_has_row,
    present,
)


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    Predicate = Callable[[Mapping[str, object], tuple[str, ...]], bool]


PREDICATES: Mapping[str, Predicate] = MappingProxyType(
    {
        "any_present": any_present.holds,
        "equals": equals.holds,
        "exclusive": exclusive.holds,
        "member_has_row": member_has_row.holds,
        "present": present.holds,
    }
)
