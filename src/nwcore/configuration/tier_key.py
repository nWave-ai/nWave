"""A configuration key of a mode and the view its reader reads through: the key's name and the keys the view holds.

A reader that runs its own admission over the raw reading of a tier (the command bound) needs only the view. A declared key
with the words of its refusal is a DeclaredKey, which holds a TierKey. The view holds the key alone unless reads names more.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.tier_files import read_tier


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.configuration.configuration_mode import ConfigurationMode
    from nwcore.configuration.tier_reading import TierReading


@dataclass(frozen=True)
class TierKey:
    mode: ConfigurationMode
    name: str
    reads: tuple[str, ...] = ()

    def view(self) -> ConfigurationMode:
        """The mode restricted to the keys this key's reader holds; a name the mode does not declare is a programming error."""
        return self.mode.view(self.reads or (self.name,))

    def tier_reading(self, tier: str, project_root: Path, home: Path) -> TierReading:
        """The raw reading of the tier for this view, without the shape refusal: the caller runs its own admission."""
        return read_tier(
            self.view(),
            tier,
            ConfigurationLocations.of(project_root, home=home),
        )
