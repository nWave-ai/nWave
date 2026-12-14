"""Reads lanes.trunk, the trunk the project names, from the repository's configuration and then the global one.

The same two tiers in the same order as the storage keys; the other keys of those files belong to other owners and are
left alone. A tier that is not usable is refused with the storage reader's wording; the trunk is checked by the key table
(the same check nwdes applies), so a value the reader returns is a branch name git accepts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwcore.domain.configuration.common_keys import (
    LANES_OPEN_LIMIT,
    LANES_OPEN_LIMIT_DEFAULT,
    LANES_ROOT,
    LANES_TRUNK,
)
from nwcore.domain.lane.placement import DEFAULT_LANES_ROOT
from nwcore.domain.storage.storage_settings import unusable_settings
from nwexpress.domain.configuration_refusal import configuration_refusal


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.configuration import TierReading


def configured_lanes_root(main: Path, home: Path) -> str:
    """The lanes.root of the main checkout, a folder under the repository, or the default lanes when no file names one."""
    from nwcore.configuration.tier_refusal_reader import read_declared_tier
    from nwexpress.configuration.mode import NWEXPRESS_TABLE

    value = read_declared_tier(
        NWEXPRESS_TABLE.view((LANES_ROOT,)),
        REPOSITORY,
        main,
        home,
        refusal=configuration_refusal,
        unusable=_unusable_tier,
    ).values.get(LANES_ROOT)
    return DEFAULT_LANES_ROOT if value is None else value


def configured_trunk(main: Path, home: Path) -> str | None:
    """The configured trunk of the main checkout, or None when no tier names one."""
    from nwcore.configuration.tier_refusal_reader import read_declared_tier
    from nwexpress.configuration.mode import NWEXPRESS_TABLE

    for tier in (REPOSITORY, GLOBAL):
        trunk = read_declared_tier(
            NWEXPRESS_TABLE.view((LANES_TRUNK,)),
            tier,
            main,
            home,
            refusal=configuration_refusal,
            unusable=_unusable_tier,
        ).values.get(LANES_TRUNK)
        if trunk is not None:
            return trunk
    return None


def configured_open_limit(main: Path, home: Path) -> object:
    """The lanes.open_limit of the repository tier, or the default 4 when no file names one. It is read in the same tiers as the
    trunk and checked by the key table, so the value returned is a whole number of at least 1."""
    from nwcore.configuration.tier_refusal_reader import read_declared_tier
    from nwexpress.configuration.mode import NWEXPRESS_TABLE

    value = read_declared_tier(
        NWEXPRESS_TABLE.view((LANES_OPEN_LIMIT,)),
        REPOSITORY,
        main,
        home,
        refusal=configuration_refusal,
        unusable=_unusable_tier,
    ).values.get(LANES_OPEN_LIMIT)
    return LANES_OPEN_LIMIT_DEFAULT if value is None else value


def _unusable_tier(reading: TierReading) -> tuple[str, str, str]:
    refused = unusable_settings(reading)
    return (refused.what, refused.why, refused.how)
