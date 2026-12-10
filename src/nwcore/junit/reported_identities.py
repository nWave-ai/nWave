"""The test identities a declared verification command reports, read from its JUnit XML report.

Pure: report bytes in, outcomes out. The shell runs the declared command and reads the report;
this module decides what counts as an identity and which identities a candidate must keep.
An identity is classname::name of a JUnit testcase. Its outcome is pass, fail or skip; an
identity the report does not contain is not reported.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING

from nwcore.junit.outcome_names import FAIL, PASS, SKIP


if TYPE_CHECKING:
    from collections.abc import Mapping


def read_report(data: bytes) -> dict[str, str] | None:
    """The outcome of each identity the report names, or None when the bytes are not XML.

    A repeated identity keeps every non-pass outcome: it passes only when each run of it passes.
    """
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    outcomes: dict[str, str] = {}
    for case in root.iter("testcase"):
        identity = case.get("classname", "") + "::" + case.get("name", "")
        outcome = _outcome(case)
        previous = outcomes.get(identity)
        outcomes[identity] = (
            outcome if previous is None or outcome != PASS else previous
        )
    return outcomes


def _outcome(case: ET.Element) -> str:
    if case.find("failure") is not None or case.find("error") is not None:
        return FAIL
    if case.find("skipped") is not None:
        return SKIP
    return PASS


def not_passing(
    approved: Mapping[str, str], observed: Mapping[str, str] | None
) -> tuple[tuple[str, str | None], ...]:
    """Each identity the approval names that the candidate does not report pass, in name order.

    The second element is the outcome the candidate reports, or None when it reports nothing.
    The approved outcome is not compared: a RED-first approval records a fail, and the candidate
    must pass; what the approval fixes is the identity.
    """
    reported = observed or {}
    return tuple(
        (identity, reported.get(identity))
        for identity in sorted(approved)
        if reported.get(identity) != PASS
    )
