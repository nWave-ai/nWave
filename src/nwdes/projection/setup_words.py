"""What the examiner is told about what the project can run: its suites, its commands, or that it has nothing runnable.

A function of the project's declared setup and the workspace name; it reads nothing and holds no forwarded value: a suite shows
its approval text and the NAMES of the variables it is forwarded.
"""

from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.suites.project_setup import ProjectSetup


NOTHING_RUNNABLE = (
    "No runnable setup: the project declares no command or suite. Do not look for one or ask the host to build one; "
    "declare each unobservable row not_examined with --reason unobservable.\n"
)

COMMAND_PLACE = (
    "A probe runs a declared command with its working directory in the scratch folder of this workspace, outside the "
    "repository, and only PATH, LANG, HOME and TMPDIR reach it. A launcher that finds the repository by a relative path, "
    "or from its own location, does not resolve it there; a command that does not exit within its timeout is ended, so a "
    "server must be started by a suite.\n"
)

SUITE_RULES = (
    "Use each declared suite as user-level evidence: it is the project's own command, run with its working directory at "
    "the repository root, and its output is kept under scratch/suite-output in this workspace. Judge its outcome against the "
    "fixed expectations without reading source. Never ask the host to build a parallel harness (a stand-in provider, a "
    "served page, a clock control) while a suite exists; at most name the expectations the suites do not cover. Run each "
    "suite once and read its kept output rather than running it again.\n"
    "If a suite stops because it needs the person's approval or a variable is not set, stop and ask the person through "
    "the host, using the text it printed. Do not record not_examined for it, do not approve it yourself and never type "
    "or invent a value; the stop counts no examination round and is not a refusal of the environment. When the host says "
    "it is done, run the same verb again.\n"
)


def _suite_line(quoted: str, suite: DeclaredSuite) -> str:
    needs = ""
    if suite.needs_approval:
        needs += f" Needs the person's approval: {suite.approval}."
    if suite.forward:
        needs += (
            " Needs the variables "
            + ", ".join(suite.forward)
            + " (names only) in the caller's environment."
        )
    return (
        f"- {suite.name}: nwdes examine suite --workspace {quoted} {suite.name}"
        f" (ends at {suite.timeout.phrase}).{needs}\n"
    )


def setup_words(quoted_workspace: str, setup: ProjectSetup) -> str:
    """The lines that follow the read line of the workspace section: the probe line, the suites, or that nothing runs."""
    if setup.runs_nothing:
        return NOTHING_RUNNABLE
    probe = (
        f"Probe: nwdes examine probe --workspace {quoted_workspace} -- COMMAND ARGS\n"
        + COMMAND_PLACE
        if setup.commands
        else ""
    )
    suites = (
        "Suites the project declares:\n"
        + "".join(_suite_line(quoted_workspace, suite) for suite in setup.suites)
        + SUITE_RULES
        if setup.suites
        else ""
    )
    return probe + suites
