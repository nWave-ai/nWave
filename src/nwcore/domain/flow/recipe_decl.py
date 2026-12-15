"""One [[recipe]] row of a flow pack: the roles a prompt recipe serves, its sources in their order, and the flags the recipe
declares beyond its sources. A recipe names no template: its template is the recipe's id with the template suffix."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RecipeDecl:
    id: str
    roles: tuple[str, ...]
    sources: tuple[str, ...]
    task: str | None = None
    admits: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    review_subject: str | None = None
    slice_review_subject: str | None = None
    checks: str | None = None
