"""One [[verb]] row of a flow pack: the verb, the role that runs it, the record it acts on, its action and its core name."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VerbDecl:
    id: str
    role: str
    record: str
    action: str
    core: str
    place: str | None
    requirement: str | None
