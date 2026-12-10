"""The answers the help verb of the record command can give, one variant per answer."""

from __future__ import annotations

from enum import Enum


class HelpKind(Enum):
    NO_DIRECTORY = "no_directory"
    NOT_INITIALISED = "not_initialised"
    STEP_LIST = "step_list"
    UNKNOWN_STEP = "unknown_step"
    STEP = "step"
