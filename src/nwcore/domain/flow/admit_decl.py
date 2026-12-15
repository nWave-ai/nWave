"""One [[admit]] row of a flow pack: a precondition of one admission scope, at its place in the scope's ordered table."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdmitDecl:
    scope: str
    order: int
    predicate: str
    args: tuple[str, ...]
    refusal: str
