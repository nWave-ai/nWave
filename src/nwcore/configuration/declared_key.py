"""A declared configuration key: its view and the words of the file its tier cannot use, read by one nwcore reader.

A tool declares its keys as data, each a TierKey with the ShapeWords of its refusal, and reads them with this reader, so the
scaffolding of a read (the view, the shape checks, the words of a file the tier cannot use) is written once. The shape of the
file is nwcore's (read_declared_tier); the words are the key's. A key without words of its own is a TierKey, which a tool
reads with tier_reading and admits with its own refusals.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.tier_refusal_reader import (
    object_shape_words,
    read_declared_tier_at,
)


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from nwcore.configuration.shape_words import ShapeWords
    from nwcore.configuration.tier_key import TierKey
    from nwcore.configuration.tier_reading import TierReading


@dataclass(frozen=True)
class DeclaredKey:
    key: TierKey
    words: ShapeWords

    def reading(
        self,
        tier: str,
        project_root: Path,
        home: Path,
        refusal: Callable[[str, str, str], BaseException],
    ) -> TierReading:
        """The reading of the tier, or the refusal built from this key's words for a file the tier cannot use."""
        return self.reading_at(
            tier, ConfigurationLocations.of(project_root, home=home), refusal
        )

    def reading_at(
        self,
        tier: str,
        locations: ConfigurationLocations,
        refusal: Callable[[str, str, str], BaseException],
    ) -> TierReading:
        """The reading of the tier at locations already resolved, or the refusal built from this key's words."""
        return read_declared_tier_at(
            self.key.view(),
            tier,
            locations,
            refusal=refusal,
            unusable=object_shape_words(
                object_why=self.words.object_why,
                example=self.words.example,
                example_suffix=self.words.example_suffix,
                unreadable_why=self.words.unreadable_why,
            ),
        )

    def value(
        self,
        tier: str,
        project_root: Path,
        home: Path,
        refusal: Callable[[str, str, str], BaseException],
    ) -> object | None:
        """The value the tier declares for this key, or None when it declares none."""
        return self.reading(tier, project_root, home, refusal).values.get(self.key.name)

    def value_at(
        self,
        tier: str,
        locations: ConfigurationLocations,
        refusal: Callable[[str, str, str], BaseException],
    ) -> object | None:
        """The value the tier declares for this key at locations already resolved, or None when it declares none."""
        return self.reading_at(tier, locations, refusal).values.get(self.key.name)
