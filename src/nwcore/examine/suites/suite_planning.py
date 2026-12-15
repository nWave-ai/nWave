"""The decision to run a suite: every need the run has, found in one pass, or the plan that starts it."""

from nwcore.examine.suites.redaction import secrets_of
from nwcore.examine.suites.suite_ask import SuiteAsk
from nwcore.examine.suites.suite_plan import SuitePlan
from nwcore.examine.suites.suite_refusals import (
    needs_approval,
    program_not_started,
    variables_missing,
)
from nwcore.examine.workspace.command_environment import command_environment
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


def plan_suite(ask: SuiteAsk, wording: ExamineWording):
    """The plan that runs the suite, or every defect that stops it. A variable counts as present when the caller's
    environment holds it, whatever its value; absent ones are named, never their values."""
    suite = ask.suite
    missing = tuple(name for name in suite.forward if name not in ask.caller)
    defects = (
        *(
            ()
            if ask.program.starts
            else (program_not_started(suite, ask.program, wording),)
        ),
        *(
            (needs_approval(suite, ask.workspace, wording),)
            if suite.needs_approval
            and not any(approval.covers(suite) for approval in ask.approvals)
            else ()
        ),
        *((variables_missing(suite, missing, wording),) if missing else ()),
    )
    if defects:
        return checked(None, defects)
    forwarded = {name: ask.caller[name] for name in suite.forward}
    return Built(
        SuitePlan(
            suite.name,
            (ask.program.path, *suite.argv[1:]),
            ask.root,
            suite.timeout,
            tuple(
                {
                    **dict(
                        command_environment(
                            ask.caller.get("PATH"), ask.caller.get("LANG"), ask.scratch
                        )
                    ),
                    **forwarded,
                }.items()
            ),
            secrets_of(forwarded.values()),
        )
    )
