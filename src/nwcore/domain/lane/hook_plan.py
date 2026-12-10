"""What the commit-hook check will do to a work tree, decided from its hook files and configuration."""

from __future__ import annotations

from enum import Enum


class HookPlan(Enum):
    ALREADY_INSTALLED = "already-installed"
    INSTALL = "install"
    HOOKS_PATH_SET = "hooks-path-set"
    INSTALLER_MISSING = "installer-missing"
    NOT_DECLARED = "not-declared"
    OWN_HOOKS = "own-hooks"
    IN_PLACE_HOOKS = "in-place-hooks"
