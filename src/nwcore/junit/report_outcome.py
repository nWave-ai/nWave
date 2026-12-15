"""The outcome of reading a command's open JUnit XML report: its testcases, an unreadable report, or no report.

JUnit XML is the open format that many runners emit natively. A testcase with a failure element failed an
assertion; one with an error element did not complete its setup; a testcase absent from the report did not run.
The parse reads only that format, so no runner's console line is ever read.
"""

from __future__ import annotations

from nwcore.junit.no_report import NoReport
from nwcore.junit.read_report import ReadReport
from nwcore.junit.unreadable_report import UnreadableReport


ReportOutcome = ReadReport | UnreadableReport | NoReport
