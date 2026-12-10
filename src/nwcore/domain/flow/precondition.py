"""One row of a precondition table: the predicate it checks, the facts the predicate reads, and the refusal it names on failure."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Precondition:
    """order: the row's place in its table. predicate: a name of the closed predicate vocabulary. args: the names of the
    facts the predicate reads, in the order it reads them. refusal: the name the caller words when the row does not hold."""

    order: int
    predicate: str
    args: tuple[str, ...]
    refusal: str
