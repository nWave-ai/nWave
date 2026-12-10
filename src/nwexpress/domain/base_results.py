"""The verdict of the chosen tests on a JUnit report: each chosen test must be in the report and every occurrence of it must have passed.

Pure over the report's testcases. A test named in the chosen list and absent from the report counts as not passed, so a
test that was never run cannot close the step. A test that appears more than once counts as passed only when every one
of its occurrences passed: one passing copy does not hide a failing, errored or skipped copy of the same name.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

from nwcore.junit.report_status import ReportStatus


if TYPE_CHECKING:
    from nwcore.junit.report_case import ReportCase


def unpassed_chosen_tests(
    chosen: Sequence[str], cases: Iterable[ReportCase]
) -> tuple[str, ...]:
    """The chosen tests that are absent from the report or have any occurrence that did not pass, in the order chosen."""
    statuses: dict[str, list[str]] = {}
    for case in cases:
        statuses.setdefault(case.full_name, []).append(case.status)

    def green(name: str) -> bool:
        occurrences = statuses.get(name, [])
        return bool(occurrences) and all(
            status == ReportStatus.PASSED for status in occurrences
        )

    return tuple(dict.fromkeys(name for name in chosen if not green(name)))
