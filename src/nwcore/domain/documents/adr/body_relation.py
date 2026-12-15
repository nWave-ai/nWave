from __future__ import annotations

from enum import Enum

from nwcore.domain.documents.adr.unavailable import Unavailable


class BodyRelation(Enum):
    Equal = "equal"
    Different = "different"
    Unavailable = "unavailable"


def body_relation(left, right) -> BodyRelation:
    if left is None or right is None:
        return BodyRelation.Different
    pairs = tuple(zip(left, right, strict=True))
    known = tuple(
        (before, after)
        for before, after in pairs
        if not isinstance(before, Unavailable) and not isinstance(after, Unavailable)
    )
    if any(before != after for before, after in known):
        return BodyRelation.Different
    return BodyRelation.Equal if len(known) == len(pairs) else BodyRelation.Unavailable
