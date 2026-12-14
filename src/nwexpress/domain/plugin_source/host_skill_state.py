"""The state of one skill file against the receipt: written as recorded, gone, or changed since."""

from __future__ import annotations

import hashlib
from enum import Enum


class HostSkillState(Enum):
    INSTALLED = "installed"
    MISSING = "missing"
    CHANGED = "changed"
    UNKNOWN = "unknown"

    @staticmethod
    def of(found: bytes | None, sha256: str) -> HostSkillState:
        if found is None:
            return HostSkillState.MISSING
        if hashlib.sha256(found).hexdigest() == sha256:
            return HostSkillState.INSTALLED
        return HostSkillState.CHANGED
