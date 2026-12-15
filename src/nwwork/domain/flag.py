"""The flags of this slice: INDETERMINATE names a fact that a git query could not read."""

from enum import Enum


class Flag(Enum):
    INDETERMINATE = "INDETERMINATE"
