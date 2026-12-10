"""A JUnit report that was read: the testcases it holds, in document order."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.junit.report_case import ReportCase


@dataclass(frozen=True)
class ReadReport:
    cases: tuple[ReportCase, ...]
