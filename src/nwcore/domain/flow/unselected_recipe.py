"""The outcome of recipe selection when no recipe is selected: the outcome says whether the role or the task names none."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.selection_outcome import SelectionOutcome


@dataclass(frozen=True)
class UnselectedRecipe:
    outcome: SelectionOutcome
