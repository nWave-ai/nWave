"""The counts one recorded test run holds, read from the value the record kept when the tool parsed the run's report.

This is the one place that turns a recorded run into counts. The report format belongs to the reader that parsed it at record
time; a port for other formats replaces the reader there, and this function keeps returning the same counts for the rest of
the tool.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class RecordedRunCounts:
    @staticmethod
    def of(value: Mapping[str, Any]) -> Mapping[str, int]:
        """The counts of the run a recorded field value holds; empty when the value holds no run."""
        tests = value.get("tests")
        if not isinstance(tests, Mapping):
            return {}
        return dict(tests.get("counts", {}))
