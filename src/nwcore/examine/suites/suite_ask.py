"""What a run of one suite is asked: the suite, what the host found of its program, the caller's environment and where it runs."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.suites.program_lookup import ProgramLookup
from nwcore.examine.suites.suite_approval import SuiteApproval


@dataclass(frozen=True)
class SuiteAsk:
    """One request to run a suite. ``caller`` holds the caller's variables, so it is not shown in a repr. ``root`` is the
    repository root the suite runs from, ``scratch`` the folder of the workspace it gets as HOME and TMPDIR, ``workspace`` the
    workspace a person's approval was recorded for."""

    suite: DeclaredSuite
    program: ProgramLookup
    caller: Mapping[str, str] = field(repr=False)
    approvals: tuple[SuiteApproval, ...]
    root: str
    scratch: str
    workspace: str
