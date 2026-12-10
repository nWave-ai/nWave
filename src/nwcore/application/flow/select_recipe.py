"""Selects the one declared recipe a role's candidates, a task and a phase flag name.

The decision reads plain values only: the candidates the caller gathered for the role, the effective task and whether a
phase was given. It words no refusal; the caller maps each unselected outcome to its wording.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.flow.selected_recipe import SelectedRecipe
from nwcore.domain.flow.selection_outcome import SelectionOutcome
from nwcore.domain.flow.unselected_recipe import UnselectedRecipe


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.flow.recipe_candidate import RecipeCandidate


def select_recipe(
    candidates: Sequence[RecipeCandidate], task: str | None, phase_given: bool
) -> SelectedRecipe | UnselectedRecipe:
    if not candidates:
        return UnselectedRecipe(SelectionOutcome.UNKNOWN_ROLE)
    matching = tuple(
        candidate for candidate in candidates if candidate.recipe.task == task
    )
    if not matching:
        return UnselectedRecipe(SelectionOutcome.NO_TASK)
    if len(matching) > 1:
        matching = tuple(
            candidate for candidate in matching if candidate.takes_phase == phase_given
        )
    return SelectedRecipe(matching[0].recipe)
