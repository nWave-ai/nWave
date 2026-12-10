"""The limits this tool holds a command's output and its slowest testcases to; nwcore takes them as arguments."""

from __future__ import annotations


class OutputLimits:
    TAIL_LINES = 40
    SLOWEST_KEPT = 10
