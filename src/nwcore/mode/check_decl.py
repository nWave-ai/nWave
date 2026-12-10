"""A declared [[check]] row of an api = 1 flow file: its id, the step it runs in, its kind, its order and the judge it names."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckDecl:
    id: str
    step: str
    kind: str
    order: int
    judge: str
