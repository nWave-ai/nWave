"""The nwexpress key table: the keys nwexpress declares and the common keys it reads, read only through views.

The common keys are rows of nwcore's key table, read with nwdes' checks and policies (ADR-CORE-003 D1.2). The request,
command and state keys are nwexpress's own. Each reader reads a view of this table, the one key its command reads
(ADR-CORE-003 D1.7), so a value another reader owns never refuses it. Every view reads its file as the shared reader does:
a directory at the path and a duplicate JSON key are refused, and a path that is absent is no configuration. The storage
mode is declared by the shared kernel in nwcore.domain.storage.mode.
"""

from nwcore.adapters.configuration.common_table import common_key_table
from nwcore.configuration import ConfigKey, ConfigurationMode
from nwcore.configuration.config_key import ABSENT_IF_NULL, IGNORE
from nwcore.configuration.tiers import GLOBAL_TIER, REPOSITORY_TIERS
from nwcore.domain.configuration import common_keys
from nwcore.domain.configuration.checks.folders import absolute_folder
from nwexpress.configuration import checks
from nwexpress.configuration.keys import (
    COMMAND_BOUND,
    PLUGINS,
    PROSE_ROOTS,
    REQUEST_DOMAINS,
    SKILLS_DIRECTORY,
    STATE_STRATEGY,
)


COMMON = common_key_table()

NWEXPRESS_TABLE = ConfigurationMode(
    name="nwexpress",
    keys=(
        COMMON.key(common_keys.EXAMINE_LEVEL),
        COMMON.key(common_keys.REVIEW_MAX_ROUNDS),
        COMMON.key(common_keys.LANES_ROOT),
        COMMON.key(common_keys.REVIEW_CLASS_DECISION),
        COMMON.key(common_keys.EXAMINE_SIZES),
        COMMON.key(common_keys.REVIEW_SLICE_SIZES),
        ConfigKey(
            REQUEST_DOMAINS,
            checks.accept_any,
            None,
            tiers=REPOSITORY_TIERS,
            non_object_parent=ABSENT_IF_NULL,
            parent_why="Expected an object containing domains.",
        ),
        ConfigKey(
            PROSE_ROOTS,
            checks.prose_roots,
            None,
            tiers=REPOSITORY_TIERS,
            non_object_parent=ABSENT_IF_NULL,
            parent_why="Expected an object containing roots.",
        ),
        COMMON.key(common_keys.JEV),
        COMMON.key(common_keys.LANES_TRUNK),
        COMMON.key(common_keys.LANES_OPEN_LIMIT),
        COMMON.key(common_keys.CACHE_DIRECTORY),
        ConfigKey(
            SKILLS_DIRECTORY,
            absolute_folder,
            None,
            tiers=GLOBAL_TIER,
            outside_tiers=IGNORE,
            non_object_parent=ABSENT_IF_NULL,
            parent_why="Expected an object containing directory.",
        ),
        ConfigKey(
            COMMAND_BOUND,
            checks.accept_any,
            None,
            tiers=REPOSITORY_TIERS,
            non_object_parent=ABSENT_IF_NULL,
            parent_why="Expected an object containing bound.",
        ),
        ConfigKey(
            STATE_STRATEGY,
            checks.state_strategy,
            checks.DOCUMENT,
            tiers=REPOSITORY_TIERS,
            non_object_parent=ABSENT_IF_NULL,
            parent_why="Expected an object containing strategy.",
        ),
        ConfigKey(
            PLUGINS,
            checks.plugin_names,
            None,
            tiers=REPOSITORY_TIERS,
        ),
    ),
)
