"""The one writer of the repository configuration file: it sets one top-level key and keeps every other key of the file.

The file is located where the shared reader locates it: under the repository root (the main checkout for a linked worktree),
never under the folder the command runs in. The writer reads the file only through the shared reader, creates the configuration
folder of that root from its location row when it is absent, and writes the key back. A file that is not one JSON object is
refused and left as it is.
"""

from __future__ import annotations

import json
from pathlib import Path

from nwcore.configuration.configuration_locations import ConfigurationLocations
from nwcore.configuration.tier_files import read_repository_document, tier_location
from nwcore.configuration.tiers import REPOSITORY
from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwcore.result.outcome import Built, Refused


def write_repository_key(
    project_root: Path, key: str, value: object
) -> Built | Refused:
    """Sets one top-level key of the repository configuration; the other keys keep their values and order."""
    read = read_repository_document(project_root)
    if isinstance(read, Refused):
        return read
    document = dict(read.value)
    document[key] = value
    locations = ConfigurationLocations.of(project_root)
    path = tier_location(REPOSITORY, locations)
    Path(locations.repository_root).joinpath(
        *COMMON_LOCATIONS.segments("configuration")
    ).mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return Built(None)
