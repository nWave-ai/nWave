"""What a command's declared report holds once the command has run: no file, a file that is not a report, or a report read."""

from __future__ import annotations

from enum import StrEnum


class ReportState(StrEnum):
    NONE = "none"
    UNREADABLE = "unreadable"
    READ = "read"
