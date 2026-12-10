"""The outcome of recipe selection when one declared recipe is selected: the recipe is always present."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.recipe_decl import RecipeDecl


@dataclass(frozen=True)
class SelectedRecipe:
    recipe: RecipeDecl
