"""The host's decision to record a person's approval of one suite."""

from nwcore.examine.suites.suite_approval import SuiteApproval
from nwcore.examine.suites.suite_refusals import (
    empty_word,
    nothing_to_approve,
    unknown_suite,
)
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


def approve_suite(
    name: str,
    by: str,
    suites,
    held: tuple[SuiteApproval, ...],
    wording: ExamineWording,
):
    """The approvals to hold once the person's word is recorded, or every defect that refuses it."""
    suite = next((candidate for candidate in suites if candidate.name == name), None)
    defects = (
        *(
            (unknown_suite(name, tuple(each.name for each in suites), wording),)
            if suite is None
            else ()
        ),
        *((empty_word(wording),) if not by.strip() else ()),
        *(
            (nothing_to_approve(suite, wording),)
            if suite is not None and not suite.needs_approval
            else ()
        ),
    )
    if defects:
        return checked(None, defects)
    return Built(SuiteApproval.of(suite, by.strip()).replacing(held))
