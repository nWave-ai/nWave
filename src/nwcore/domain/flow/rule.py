"""One row of a rule table: a predicate that must hold for each subject of its scope and member, and the refusal it names when it does not.

A [[rule]] row of a flow pack reads into this type; the rows of the built-in table of the design rules are values of it too.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    scope: str
    member: str
    predicate: str
    args: tuple[str, ...]
    refusal: str
