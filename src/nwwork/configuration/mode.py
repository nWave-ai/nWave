"""The nwwork configuration mode: its keys as data. The work namespace is closed, so an unlisted work key is refused.

The trunk is the common row of nwcore's key table, which has no default: a project without a trunk is refused.
"""

from nwcore.adapters.configuration.common_table import common_key_table
from nwcore.configuration import ConfigKey, ConfigurationMode
from nwcore.configuration.tiers import REPOSITORY_TIERS
from nwcore.domain.configuration import common_keys
from nwwork.configuration.checks import (
    layout_check,
    store_directory_check,
    wip_limit_check,
)
from nwwork.configuration.keys import (
    LANES_LAYOUT,
    STORE_DIRECTORY_DEFAULT,
    WIP_LIMIT_DEFAULT,
    WIP_LIMITS,
    WORK_DIRECTORY,
)


COMMON = common_key_table()

NWWORK_MODE = ConfigurationMode(
    name="nwwork",
    keys=(
        COMMON.key(common_keys.LANES_TRUNK),
        COMMON.key(common_keys.LANES_ROOT),
        COMMON.key(common_keys.LANES_OPEN_LIMIT),
        # No default is declared here: layout_in_effect builds it from lanes.root (ADR-CORE-003 A2 row 22).
        ConfigKey(LANES_LAYOUT, layout_check, None, tiers=REPOSITORY_TIERS),
        ConfigKey(
            WORK_DIRECTORY,
            store_directory_check,
            STORE_DIRECTORY_DEFAULT,
            tiers=REPOSITORY_TIERS,
        ),
        ConfigKey(
            WIP_LIMITS,
            wip_limit_check,
            WIP_LIMIT_DEFAULT,
            tiers=REPOSITORY_TIERS,
        ),
    ),
    closed=("work",),
)
