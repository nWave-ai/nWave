"""The nwdes key table: every key nwdes declares, the common keys included, read only through views.

nwdes declares no closed namespace and reads the file strictly: a duplicate key is a refusal, and a directory at the
configuration path is a refusal. A non-object section is refused once for nwdes (the section is one unit), and each key
of a non-object lanes or adr section is refused on its own, as the base refusals always were. The common keys take their
rows from nwcore's table, so every tool reads them with one declaration.
"""

from nwcore.adapters.configuration.common_table import common_key_table
from nwcore.configuration import ConfigKey, ConfigurationMode
from nwcore.configuration.config_key import IGNORE, REFUSE_SECTION
from nwcore.configuration.tiers import REPOSITORY_TIERS, SCOPE_TIER
from nwcore.domain.configuration import common_keys
from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.document_folder import (
    document_container_keys,
    document_folder_keys,
)
from nwdes.configuration import checks, keys


NWDES_SECTION_WHY = "Expected an object."
COMMON = common_key_table()

NWDES_TABLE = ConfigurationMode(
    name="nwdes",
    keys=(
        ConfigKey(
            keys.ADR_DIRECTORY,
            checks.directory_check,
            None,
            tiers=REPOSITORY_TIERS,
            parent_why="Expected an object containing directory.",
        ),
        COMMON.key(common_keys.LANES_ROOT),
        COMMON.key(common_keys.LANES_TRUNK),
        COMMON.key(common_keys.LANES_DISPOSABLE),
        COMMON.key(common_keys.LANES_OPEN_LIMIT),
        ConfigKey(
            keys.NWDES_DIRECTORY,
            checks.directory_check,
            None,
            tiers=SCOPE_TIER,
            outside_tiers=IGNORE,
            non_object_parent=REFUSE_SECTION,
            parent_why=NWDES_SECTION_WHY,
        ),
        ConfigKey(
            keys.FEATURE_DIRECTORY,
            checks.directory_check,
            None,
            tiers=REPOSITORY_TIERS,
            outside_tiers=IGNORE,
            non_object_parent=REFUSE_SECTION,
            parent_why=NWDES_SECTION_WHY,
        ),
        ConfigKey(
            keys.EPIC_DIRECTORY,
            checks.directory_check,
            None,
            tiers=REPOSITORY_TIERS,
            outside_tiers=IGNORE,
            non_object_parent=REFUSE_SECTION,
            parent_why=NWDES_SECTION_WHY,
        ),
        ConfigKey(
            keys.PROJECT_DIRECTORY,
            checks.directory_check,
            None,
            tiers=REPOSITORY_TIERS,
            outside_tiers=IGNORE,
            non_object_parent=REFUSE_SECTION,
            parent_why=NWDES_SECTION_WHY,
        ),
        COMMON.key(common_keys.REVIEW_MAX_ROUNDS),
        # A non-object review object is refused once, by review.max_rounds; basis is ignored there, as the base was.
        COMMON.key(common_keys.REVIEW_BASIS),
        COMMON.key(common_keys.REVIEW_CLASS_DECISION),
        COMMON.key(common_keys.EXAMINE_LEVEL),
        COMMON.key(common_keys.DOCUMENTS_ROOT),
        COMMON.key(common_keys.DOCUMENTS_PROTECTED),
        COMMON.key(common_keys.DOCUMENTS_READABLE_BRIEF),
        COMMON.key(common_keys.DOCUMENTS_HTML),
        COMMON.key(common_keys.MODEL_RUNTIME),
        COMMON.key(common_keys.JEV),
        COMMON.key(common_keys.CACHE_DIRECTORY),
        *(COMMON.key(key) for key in document_folder_keys(COMMON_LOCATION_ROWS)),
        *(COMMON.key(key) for key in document_container_keys(COMMON_LOCATION_ROWS)),
    ),
)
