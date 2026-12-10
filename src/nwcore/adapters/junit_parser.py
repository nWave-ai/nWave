"""The default parse-junit adapter: it reads one JUnit XML report through the existing parse function of nwcore.junit.

It adds no behaviour: the report outcome is the parse function's own value, unchanged.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.junit.parse_report import parse_report


if TYPE_CHECKING:
    from nwcore.junit.report_outcome import ReportOutcome


class JunitParser:
    def parse(self, text: str) -> ReportOutcome:
        return parse_report(text)
