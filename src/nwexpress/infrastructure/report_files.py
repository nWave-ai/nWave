"""The report port of the declared-command pair over nwexpress's report file: it removes a declared report before a run and reads it after.

The file is read and parsed by ReportFile; this adapter only names the state the judges read (none, unreadable or read,
with the test count) and keeps the nwexpress report outcome as the payload the record needs for its journal value.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.checks import ReportRead, ReportState
from nwcore.junit.no_report import NoReport
from nwcore.junit.unreadable_report import UnreadableReport
from nwexpress.infrastructure.report_file import ReportFile


if TYPE_CHECKING:
    from nwcore.junit.report_outcome import ReportOutcome


class FileReports:
    def remove(self, root: str, declared: str) -> None:
        ReportFile.remove(Path(root), declared)

    def read(self, root: str, declared: str) -> ReportRead[ReportOutcome]:
        outcome = ReportFile.read(Path(root), declared)
        if isinstance(outcome, NoReport):
            return ReportRead(
                state=ReportState.NONE, reason="", tests=0, payload=outcome
            )
        if isinstance(outcome, UnreadableReport):
            return ReportRead(
                state=ReportState.UNREADABLE,
                reason=outcome.reason,
                tests=0,
                payload=outcome,
            )
        return ReportRead(
            state=ReportState.READ,
            reason="",
            tests=len(outcome.cases),
            payload=outcome,
        )
