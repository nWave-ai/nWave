"""The rows of the common configuration keys: declared once, read by nwdes, nwexpress and nwwork (ADR-CORE-003 D1.1).

Each row takes the nwdes policies: nwdes is the standard (ADR-CORE-003 title). Where a tool read a key with another
policy before, the row here replaces it; the expected-change table of P3 records every such difference.
"""

from nwcore.configuration.config_key import IGNORE, IGNORE_PARENT
from nwcore.configuration.tiers import GLOBAL_TIER, REPOSITORY_TIERS
from nwcore.domain.configuration.common_keys import (
    CACHE_DIRECTORY,
    DOCUMENTS_HTML,
    DOCUMENTS_PROTECTED,
    DOCUMENTS_PROTECTED_DEFAULT,
    DOCUMENTS_READABLE_BRIEF,
    DOCUMENTS_ROOT,
    DOCUMENTS_ROOT_DEFAULT,
    EXAMINE_LEVEL,
    EXAMINE_PUBLIC,
    EXAMINE_SIZES,
    EXAMINE_SIZES_DEFAULT,
    JEV,
    LANES_DISPOSABLE,
    LANES_OPEN_LIMIT,
    LANES_OPEN_LIMIT_DEFAULT,
    LANES_ROOT,
    LANES_TRUNK,
    MODEL_RUNTIME,
    REVIEW_BASIS,
    REVIEW_CLASS_DECISION,
    REVIEW_MAX_ROUNDS,
    REVIEW_SLICE_SIZES,
    REVIEW_SLICE_SIZES_DEFAULT,
)
from nwcore.domain.configuration.key_row import KeyRow
from nwcore.domain.lane.placement import DEFAULT_LANES_ROOT
from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.document_folder import (
    document_container_keys,
    document_folder_keys,
)


COMMON_ROWS = (
    KeyRow(
        LANES_ROOT,
        "lanes_root",
        default=DEFAULT_LANES_ROOT,
        tiers=REPOSITORY_TIERS,
        parent_why="Expected a lanes object.",
    ),
    KeyRow(
        LANES_TRUNK,
        "trunk_branch",
        tiers=REPOSITORY_TIERS,
        parent_why="Expected a lanes object.",
    ),
    KeyRow(
        LANES_DISPOSABLE,
        "pattern_list",
        tiers=REPOSITORY_TIERS,
        parent_why="Expected a lanes object.",
    ),
    KeyRow(
        LANES_OPEN_LIMIT,
        "open_limit",
        default=LANES_OPEN_LIMIT_DEFAULT,
        tiers=REPOSITORY_TIERS,
        parent_why="Expected a lanes object.",
    ),
    KeyRow(
        REVIEW_MAX_ROUNDS,
        "review_rounds",
        limits="review",
        tiers=REPOSITORY_TIERS,
        section=True,
    ),
    KeyRow(
        REVIEW_BASIS,
        "review_choice",
        tiers=REPOSITORY_TIERS,
        non_object_parent=IGNORE_PARENT,
    ),
    KeyRow(
        REVIEW_CLASS_DECISION,
        "review_choice",
        tiers=REPOSITORY_TIERS,
        non_object_parent=IGNORE_PARENT,
    ),
    KeyRow(
        REVIEW_SLICE_SIZES,
        "size_list",
        default=REVIEW_SLICE_SIZES_DEFAULT,
        tiers=REPOSITORY_TIERS,
        non_object_parent=IGNORE_PARENT,
    ),
    KeyRow(
        EXAMINE_LEVEL,
        "examine_level",
        limits="examine",
        tiers=REPOSITORY_TIERS,
        outside_tiers=IGNORE,
        parent_why="Expected an object containing level.",
    ),
    KeyRow(
        EXAMINE_PUBLIC,
        "public_paths",
        tiers=REPOSITORY_TIERS,
        parent_why="examine must be a JSON object that holds public",
    ),
    KeyRow(
        EXAMINE_SIZES,
        "size_list",
        default=EXAMINE_SIZES_DEFAULT,
        tiers=REPOSITORY_TIERS,
        parent_why="examine must be a JSON object that holds sizes",
    ),
    KeyRow(
        DOCUMENTS_ROOT,
        "document_root",
        default=DOCUMENTS_ROOT_DEFAULT,
        tiers=REPOSITORY_TIERS,
        parent_why="Expected an object containing root.",
    ),
    KeyRow(
        DOCUMENTS_PROTECTED,
        "protected_folders",
        default=DOCUMENTS_PROTECTED_DEFAULT,
        tiers=REPOSITORY_TIERS,
        parent_why="Expected an object containing protected.",
    ),
    KeyRow(
        DOCUMENTS_READABLE_BRIEF,
        "readable_brief",
        tiers=REPOSITORY_TIERS,
        non_object_parent=IGNORE_PARENT,
    ),
    KeyRow(
        DOCUMENTS_HTML,
        "html_flag",
        tiers=REPOSITORY_TIERS,
        non_object_parent=IGNORE_PARENT,
    ),
    KeyRow(MODEL_RUNTIME, "runtime_roles", tiers=REPOSITORY_TIERS),
    KeyRow(JEV, "jev_consent", tiers=REPOSITORY_TIERS),
    KeyRow(
        CACHE_DIRECTORY,
        "absolute_folder",
        tiers=GLOBAL_TIER,
        parent_why="Expected an object containing directory.",
    ),
    *(
        KeyRow(
            key,
            "document_root",
            tiers=REPOSITORY_TIERS,
            parent_why="Expected an object containing directory.",
        )
        for key in document_folder_keys(COMMON_LOCATION_ROWS)
    ),
    *(
        KeyRow(
            key,
            "container_folder",
            tiers=REPOSITORY_TIERS,
            parent_why="Expected an object containing container.",
        )
        for key in document_container_keys(COMMON_LOCATION_ROWS)
    ),
)
