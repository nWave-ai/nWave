"""Reads a configuration key that holds one word of a closed list, from the tiers a mode declares.

A tier that declares nothing leaves the choice to the next tier (repository, then global); no tier declaring it gives None.
A file that cannot be read, a parent that is not an object, or a word outside the list is refused with WHAT, WHY and HOW,
because a silent default would change what the project asked for. The caller names the refusal it raises: a factory
called with WHAT, WHY and HOW, so each tool keeps its own refusal type and wording.

This module is the shell: it reads each tier in precedence order and hands the reading to the pure decision in
closed_word_decision (nwcore.domain.configuration). A lower tier is read only when the higher one declares no word.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.tier_files import read_tier
from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwcore.domain.configuration.closed_word_decision import decide_word


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from nwcore.configuration.closed_choice import ClosedChoice


def effective_word(
    choice: ClosedChoice,
    project_root: Path,
    home: Path,
    refusal: Callable[[str, str, str], BaseException],
) -> str | None:
    """The word of the repository tier, else of the global tier, else None."""
    locations = ConfigurationLocations.of(project_root, home=home)
    for tier in (REPOSITORY, GLOBAL):
        declared = decide_word(choice, read_tier(choice.mode, tier, locations), refusal)
        if declared is not None:
            return declared
    return None
