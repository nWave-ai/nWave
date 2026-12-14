"""The one reader of the configuration files: it locates each tier from the locations it is given and reads its bytes.

The project root, the home folder, the global file and the scope are arguments; nothing here reads the environment
or the process home. No other module reads a configuration file. An unreadable file is a defect of its tier, not a
crash.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.precedence import resolve
from nwcore.configuration.tier_parse import parse_tier
from nwcore.configuration.tier_reading import TierReading
from nwcore.configuration.tiers import GLOBAL, PRECEDENCE, REPOSITORY, SCOPE
from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nwcore.configuration.configuration import Configuration
    from nwcore.configuration.configuration_mode import ConfigurationMode
    from nwcore.configuration.configuration_scope import ConfigurationScope


def tier_location(tier: str, locations: ConfigurationLocations) -> Path | None:
    if tier == GLOBAL:
        if locations.global_file is not None:
            return Path(locations.global_file)
        if locations.home is None:
            return None
        return Path(locations.home).joinpath(
            *COMMON_LOCATIONS.segments("home.configuration.file")
        )
    if tier == REPOSITORY:
        return Path(locations.repository_root).joinpath(
            *COMMON_LOCATIONS.segments("configuration.file")
        )
    if tier == SCOPE and locations.scope is not None:
        return Path(locations.root).joinpath(
            *COMMON_LOCATIONS.segments("configuration"),
            locations.scope.directory,
            locations.scope.id,
            COMMON_LOCATIONS.segment("configuration.file"),
        )
    return None


def read_tier(
    mode: ConfigurationMode, tier: str, locations: ConfigurationLocations
) -> TierReading:
    declared = frozenset(key.name for key in mode.keys)
    path = tier_location(tier, locations)
    if path is None:
        return TierReading(tier=tier, source="", declared=declared)
    try:
        data = _bytes_at(path)
    except FileNotFoundError:
        return TierReading(tier=tier, source=str(path), declared=declared)
    except OSError as error:
        return TierReading(
            tier=tier,
            source=str(path),
            defects=(
                Defect(
                    f"ConfigurationMalformed: {path}",
                    str(error),
                    "Make this configuration file readable.",
                ),
            ),
            unknown=True,
            declared=declared,
        )
    return parse_tier(mode, tier, str(path), data)


def read_tiers(
    mode: ConfigurationMode,
    locations: ConfigurationLocations,
    tiers: Iterable[str] = PRECEDENCE,
) -> tuple[TierReading, ...]:
    return tuple(read_tier(mode, tier, locations) for tier in tiers)


def read_configuration(
    mode: ConfigurationMode,
    project_root: Path,
    home: Path | None,
    scope: ConfigurationScope | None,
    global_file: Path | None = None,
) -> Built[Configuration] | Refused:
    """The configuration in effect for a read, or a refusal that lists every defect of every tier."""
    locations = ConfigurationLocations.of(
        project_root,
        scope=scope,
        global_file=global_file,
        home=home,
    )
    return read_configuration_at(mode, locations)


def read_configuration_at(
    mode: ConfigurationMode, locations: ConfigurationLocations
) -> Built[Configuration] | Refused:
    """The configuration in effect for locations already built, so a caller that built them walks the repository once."""
    readings: Sequence[TierReading] = read_tiers(mode, locations)
    defects = [defect for reading in readings for defect in reading.defects]
    if defects:
        return checked(None, defects)
    return Built(resolve(mode, readings))


def _bytes_at(path: Path) -> bytes:
    """The bytes a configuration file holds: the one byte read of this module, shared by the tier reader and the repository reader."""
    return path.read_bytes()


def read_repository_document(project_root: Path) -> Built[dict] | Refused:
    """The repository tier's JSON object as the file holds it, for the one writer, which keeps the keys it does not change. An
    absent file is an empty object; a file that is not one JSON object is refused and not written over."""
    path = tier_location(REPOSITORY, ConfigurationLocations.of(project_root))
    if path is None or not path.exists():
        return Built({})
    try:
        document = json.loads(_bytes_at(path).decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        return checked(
            None,
            [
                Defect(
                    f"ConfigurationMalformed: {path}",
                    str(error),
                    "Make the file one JSON object.",
                )
            ],
        )
    if not isinstance(document, dict):
        return checked(
            None,
            [
                Defect(
                    f"ConfigurationMalformed: {path}",
                    "the file holds no JSON object",
                    "Make the file one JSON object.",
                )
            ],
        )
    return Built(document)
