"""What one commit-hook file of a work tree is: absent, nwexpress's generated hook, foreign or the in-place hook."""

from __future__ import annotations

from enum import Enum


class HookFile(Enum):
    ABSENT = "absent"
    GENERATED = "generated"
    FOREIGN = "foreign"
    IN_PLACE = "in-place"
