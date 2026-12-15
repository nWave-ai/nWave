"""What installing the trunk guard did to its file: written, migrated from the predecessor's, or already current."""

from __future__ import annotations

from enum import Enum


class GuardOutcome(Enum):
    INSTALLED = "installed"
    MIGRATED = "migrated"
    CURRENT = "current"
