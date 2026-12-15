"""What the commit-hook check reports after it ran: installed, kept as it was, or refused as a state it does not own."""

from __future__ import annotations

from enum import Enum


class HookOutcome(Enum):
    NOT_A_WORK_TREE = "not-a-work-tree"
    NOT_DECLARED = "not-declared"
    OWN_HOOKS_PRESENT = "own-hooks-present"
    GIT_UNAVAILABLE = "git-unavailable"
    ALREADY_INSTALLED = "already-installed"
    INSTALLED = "installed"
    INSTALLED_KEEPING_FOREIGN = "installed-keeping-foreign"
    IN_PLACE_HOOKS_PRESENT = "in-place-hooks-present"
