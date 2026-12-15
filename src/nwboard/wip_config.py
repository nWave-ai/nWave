"""Reads the WIP limits of a project from its configuration, through the one configuration reader.

The key, its default and its check belong to nwwork's configuration mode. A file that holds a value the reader refuses
stops the board with each defect's WHAT, WHY and HOW; no limit is guessed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwboard.wip_limits import WipLimits
from nwcore.configuration import ConfigurationLocations, read_tier
from nwcore.configuration.tiers import REPOSITORY
from nwwork.configuration.keys import WIP_LIMIT_DEFAULT, WIP_LIMITS
from nwwork.configuration.mode import NWWORK_MODE


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.result.defect import Defect


class WipConfigRefused(ValueError):
    """The project's configuration holds a WIP limit the board refuses; ``defects`` says what, why and how for each."""

    def __init__(self, defects: tuple[Defect, ...]) -> None:
        super().__init__(f"{len(defects)} configuration defect(s)")
        self.defects = defects


def read_wip_limits(main: Path) -> WipLimits:
    reading = read_tier(NWWORK_MODE, REPOSITORY, ConfigurationLocations.of(main))
    if reading.defects:
        raise WipConfigRefused(tuple(reading.defects))
    given = dict(reading.values.get(WIP_LIMITS, {}))
    limits = {**WIP_LIMIT_DEFAULT, **given}
    return WipLimits(
        large=int(limits["L"]), medium=int(limits["M"]), small=int(limits["S"])
    )
