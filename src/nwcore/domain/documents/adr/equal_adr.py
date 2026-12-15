from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_match_unavailable import AdrMatchUnavailable
from nwcore.domain.documents.adr.adr_rank import adr_rank
from nwcore.domain.documents.adr.body_relation import BodyRelation, body_relation
from nwcore.domain.documents.adr.unavailable import Unavailable
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription


def equal_adr(
    register, prefix, body, predecessor: AdrDescription | None, unavailable
) -> Built[AdrDescription | None] | AdrMatchUnavailable:
    def relation(candidate):
        if isinstance(prefix, Unavailable) or isinstance(
            candidate.identity.prefix, Unavailable
        ):
            return BodyRelation.Unavailable
        if candidate.identity.prefix != prefix:
            return BodyRelation.Different
        if candidate.identity in unavailable:
            return BodyRelation.Unavailable
        if predecessor is not None and candidate.status != "Accepted":
            return BodyRelation.Different
        return body_relation(candidate.body, body)

    matches = (
        (candidate, relation(candidate))
        for candidate in sorted(register, key=adr_rank, reverse=True)
        if predecessor is None or candidate.identity != predecessor.identity
    )
    match = next(
        (
            (candidate, result)
            for candidate, result in matches
            if result != BodyRelation.Different
        ),
        (None, BodyRelation.Equal),
    )
    return (
        AdrMatchUnavailable()
        if match[1] == BodyRelation.Unavailable
        else Built(match[0])
    )
