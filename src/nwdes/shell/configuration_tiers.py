"""nwdes's reads of the configuration tiers: nwcore's reader over a view of the nwdes key table, with the tier names nwdes uses.

The global file is named by its path, as the operator gave it or as the machine configuration places it; the
repository file sits at the root of the project (the main checkout when the root is a lane); a scope file belongs to
one feature or epic and is read under the root the caller named, so a lane reads the feature file it holds. The locations
are built by ConfigurationLocations.of, the one resolver of the configuration.
"""

from pathlib import Path
from types import MappingProxyType

from nwcore.configuration import (
    ConfigurationLocations,
    ConfigurationScope,
    read_tier,
    resolve_value,
)
from nwcore.configuration.tiers import GLOBAL, REPOSITORY, SCOPE
from nwcore.result.checks import checked
from nwdes.configuration import keys
from nwdes.configuration.mode import NWDES_TABLE
from nwdes.destinations import configuration_failed
from nwdes.shell.ports import ConfigurationRead


_TIER_NAMES = {
    "global": GLOBAL,
    "repository": REPOSITORY,
    "feature": SCOPE,
    "epic": SCOPE,
}
_LANE_KEYS = (
    keys.LANES_ROOT,
    keys.LANES_TRUNK,
    keys.LANES_DISPOSABLE,
    keys.LANES_OPEN_LIMIT,
    keys.ADR_DIRECTORY,
    keys.DOCUMENTS_ROOT,
)


def read_configuration_tier(project_root, global_config, tier, scope=None, *, reads):
    """One tier as nwdes reads it: the keys the command reads, and a scope tier only for the feature or epic it belongs to."""
    configuration_scope = (
        None
        if tier in ("global", "repository") or scope is None
        else ConfigurationScope(scope.kind.lower(), scope.id)
    )
    locations = ConfigurationLocations.of(
        Path(project_root) if project_root is not None else Path(global_config),
        scope=configuration_scope,
        global_file=Path(global_config) if tier == "global" else None,
    )
    return read_tier(NWDES_TABLE.view(reads), _TIER_NAMES[tier], locations)


def read_lane_configuration(root, global_config, *, reads):
    tiers = tuple(
        read_configuration_tier(root, global_config, tier, reads=reads)
        for tier in ("global", "repository")
    )
    defects = tuple(defect for tier in tiers for defect in tier.defects)
    unavailable = checked(None, defects)
    absent = object()
    values = {}
    for key in _LANE_KEYS:
        value = resolve_value(tiers, key, absent)
        if value is not absent:
            values[key] = unavailable if value is None else value
    return ConfigurationRead(
        MappingProxyType(values), defects, configuration_failed(tiers)
    )
