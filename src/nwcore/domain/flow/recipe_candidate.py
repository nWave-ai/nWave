"""One declared recipe offered to selection, with the one fact selection reads from its sources: whether it takes a phase."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.recipe_decl import RecipeDecl


@dataclass(frozen=True)
class RecipeCandidate:
    recipe: RecipeDecl
    takes_phase: bool
