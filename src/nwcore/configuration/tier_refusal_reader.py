"""Reads one declared key of a configuration tier and refuses a file that cannot be used, with the words of the tool.

The shape of a file is the engine's: a file that cannot be read, is not one JSON object, or holds a parent object of the
wrong shape is refused; any other defect is refused with the WHAT, WHY and HOW its tier reader gave. The caller names the
refusal it raises (a factory of WHAT, WHY and HOW), the words of an unusable file and the parent object its key lives in,
so each tool keeps its own refusal type, its key and its words. The reader reads only the tier it is given.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.tier_files import read_tier


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from nwcore.configuration.configuration_mode import ConfigurationMode
    from nwcore.configuration.tier_reading import TierReading


NOT_AN_OBJECT = "Expected an object."

Words = tuple[str, str, str]


@dataclass(frozen=True)
class ParentDeclaration:
    """The object a declared key lives in: its name, the WHY of a parent of the wrong shape, and the example object."""

    name: str
    why: str
    example: str


def read_declared_tier(  # noqa: PLR0913 - each value is a declared caller decision: mode, tier, root, home, refusal, words, parent
    mode: ConfigurationMode,
    tier: str,
    project_root: Path,
    home: Path,
    *,
    refusal: Callable[[str, str, str], BaseException],
    unusable: Callable[[TierReading], Words],
    parent: ParentDeclaration | None = None,
) -> TierReading:
    """The reading of the tier, or the refusal the caller's factory builds from the words of the first defect found."""
    return read_declared_tier_at(
        mode,
        tier,
        ConfigurationLocations.of(project_root, home=home),
        refusal=refusal,
        unusable=unusable,
        parent=parent,
    )


def read_declared_tier_at(  # noqa: PLR0913 - each value is a declared caller decision: mode, tier, locations, refusal, words, parent
    mode: ConfigurationMode,
    tier: str,
    locations: ConfigurationLocations,
    *,
    refusal: Callable[[str, str, str], BaseException],
    unusable: Callable[[TierReading], Words],
    parent: ParentDeclaration | None = None,
) -> TierReading:
    """The reading of the tier at locations the caller already resolved, so a command that reads several keys resolves
    the project root once. Refusals are those of read_declared_tier."""
    reading = read_tier(mode, tier, locations)
    if reading.unknown:
        raise refusal(*unusable(reading))
    if reading.defects:
        if parent is not None:
            raise refusal(*_parent_words(reading, parent))
        raise refusal(*_defect_words(reading))
    return reading


def object_shape_words(
    *, object_why: str, example: str, example_suffix: str, unreadable_why: str
) -> Callable[[TierReading], Words]:
    """The words of an unusable file: not one JSON object, or a file that cannot be read as JSON."""

    def words(reading: TierReading) -> Words:
        path = reading.source
        why = reading.defects[0].why
        if why == NOT_AN_OBJECT:
            return (
                f"{path} is not a JSON object",
                object_why,
                f"make {path} a JSON object such as {example}{example_suffix}",
            )
        return (
            f"{path} cannot be read as JSON: {why}",
            unreadable_why,
            f"fix {path} so that it holds one JSON object, or remove it",
        )

    return words


def _parent_words(reading: TierReading, parent: ParentDeclaration) -> Words:
    path = reading.source
    return (
        f"`{parent.name}` in {path} is not an object",
        parent.why,
        f"make `{parent.name}` in {path} an object such as {parent.example}",
    )


def _defect_words(reading: TierReading) -> Words:
    first = reading.defects[0]
    return ("; ".join(defect.what for defect in reading.defects), first.why, first.how)
