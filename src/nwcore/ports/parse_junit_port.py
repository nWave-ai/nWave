"""The parse-junit port: the outcome of one JUnit XML report read as text. A report that cannot be read is a returned value."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.junit.report_outcome import ReportOutcome


class ParseJunitPort(Protocol):
    def parse(self, text: str) -> ReportOutcome: ...
