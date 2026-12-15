"""One row of a precondition table that does not hold: its place, its predicate and the refusal name the caller words."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PreconditionFailure:
    order: int
    predicate: str
    refusal: str
