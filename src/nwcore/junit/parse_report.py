"""The testcases of a JUnit XML document, or the reason it is not one; pure over its text."""

from __future__ import annotations

from typing import TYPE_CHECKING
from xml.etree import ElementTree

from nwcore.junit.read_report import ReadReport
from nwcore.junit.report_case import ReportCase
from nwcore.junit.report_status import ReportStatus
from nwcore.junit.unreadable_report import UnreadableReport


if TYPE_CHECKING:
    from nwcore.junit.report_outcome import ReportOutcome


SUITE_ROOTS = ("testsuites", "testsuite")


def parse_report(text: str) -> ReportOutcome:
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        return UnreadableReport(f"the XML does not parse: {error}")
    if root.tag not in SUITE_ROOTS:
        return UnreadableReport(
            f"the root element is '{root.tag}', not a JUnit '{SUITE_ROOTS[0]}' or '{SUITE_ROOTS[1]}'"
        )
    return ReadReport(tuple(_case(node) for node in root.iter("testcase")))


def _case(node: ElementTree.Element) -> ReportCase:
    status, kind, message = _status(node)
    return ReportCase(
        name=node.get("name") or node.get("classname") or "",
        seconds=_seconds(node.get("time")),
        status=status,
        kind=kind,
        message=message,
        classname=node.get("classname") or "",
    )


def _status(node: ElementTree.Element) -> tuple[str, str, str]:
    for tag, status in (
        ("error", ReportStatus.ERRORED),
        ("failure", ReportStatus.FAILURE),
        ("skipped", ReportStatus.SKIPPED),
    ):
        child = node.find(tag)
        if child is not None:
            return (
                status,
                child.get("type") or "",
                child.get("message") or (child.text or "").strip(),
            )
    return ReportStatus.PASSED, "", ""


def _seconds(text: str | None) -> float:
    try:
        return float(text) if text else 0.0
    except ValueError:
        return 0.0
