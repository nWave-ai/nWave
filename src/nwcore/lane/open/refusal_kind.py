"""The kinds of refusal a lane open can return. A kind is a decision and its facts; the words of a refusal belong to the
flavour that opens the lane, so nwcore never holds a sentence of what, why or how.
"""

from __future__ import annotations

from enum import Enum


class RefusalKind(Enum):
    """One kind per refusal. Each refusal carries the facts its flavour needs to word it, as LaneRefused.facts."""

    NAME_NOT_TEXT = "name-not-text"
    NAME_NOT_ONE_SEGMENT = "name-not-one-segment"
    BASE_NOT_TEXT = "base-not-text"
    TRUNK_UNUSABLE = "trunk-unusable"
    SOURCE_NOT_PATH = "source-not-path"
    DESTINATION_NOT_PATH = "destination-not-path"
    DESTINATION_MISSING = "destination-missing"
    DESTINATION_UNRESOLVABLE = "destination-unresolvable"
    NOT_A_CHECKOUT = "not-a-checkout"
    GIT_DIR_UNREADABLE = "git-dir-unreadable"
    BASE_UNRESOLVED = "base-unresolved"
    DESTINATION_EXISTS = "destination-exists"
    STORAGE_SETTINGS = "storage-settings"
    STORAGE_RAM_BACKED = "storage-ram-backed"
    STORAGE_SPACE_LOW = "storage-space-low"
    LANE_FOLDER_EXISTS = "lane-folder-exists"
    HOOKS_PATH_UNREADABLE = "hooks-path-unreadable"
    HOOKS_PATH_SET = "hooks-path-set"
    GUARD_PLACE_UNREADABLE = "guard-place-unreadable"
    GUARD_FOREIGN = "guard-foreign"
    HOOKS_CONTENTS_UNREADABLE = "hooks-contents-unreadable"
    FOLDER_UNCREATABLE = "folder-uncreatable"
    FOLDER_INSIDE_REPOSITORY = "folder-inside-repository"
    FOLDER_UNREMOVABLE = "folder-unremovable"
    WORKTREE_ADD_FAILED = "worktree-add-failed"
    ROLLBACK_STOPPED = "rollback-stopped"
    HOOKS_UNREADABLE = "hooks-unreadable"
    HOOKS_INSTALLER_MISSING = "hooks-installer-missing"
    HOOKS_PATH_SET_AT_INSTALL = "hooks-path-set-at-install"
    HOOKS_INSTALL_FAILED = "hooks-install-failed"
    HOOKS_NOT_WRITTEN = "hooks-not-written"
    LEGACY_OVERWRITE = "legacy-overwrite"
    GUARD_UNWRITABLE = "guard-unwritable"
    INSTALL_UNWRITABLE = "install-unwritable"
    EXCLUDE_UNWRITABLE = "exclude-unwritable"
    WRITE_FAILED = "write-failed"
    UNDO_UNAVAILABLE = "undo-unavailable"
    OPEN_LIMIT_HELD = "open-limit-held"
    COUNTED_LANES_UNREADABLE = "counted-lanes-unreadable"
