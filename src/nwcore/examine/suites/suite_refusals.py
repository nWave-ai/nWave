"""The refusals and stops of a suite: each reads WHAT, WHY and HOW, names the suite, and never holds a forwarded value."""

import shlex

from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.suites.program_lookup import ProgramLookup
from nwcore.examine.suites.timeout import Timeout
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.defect import Defect


_STOP = (
    "Stop: do not record not_examined, do not run anything in its place, and do not approve or set anything "
    "yourself. No examination round is counted by this stop."
)


def unknown_suite(name: str, declared: tuple[str, ...], wording: ExamineWording):
    listed = ", ".join(declared) or "none"
    return Defect(
        f"SuiteRefused: {name}",
        f"the project declares no suite named {name}. Declared suites: {listed}",
        f"Run {wording.suite_command} --workspace W NAME with one of the declared suite names.",
    )


def needs_approval(suite: DeclaredSuite, workspace: str, wording: ExamineWording):
    return Defect(
        f"SuiteNeedsApproval: {suite.name}",
        f"the project declares that a person must approve suite {suite.name}: {suite.approval}. No approval is "
        f"recorded for it in this examination workspace, and {wording.actor} cannot grant it to itself",
        f"{_STOP} Ask the person, through the host, whether suite {suite.name} may run: {suite.approval}. The person's "
        f"word is recorded by the host with its own approve verb, which needs the person at a terminal and is not part "
        f"of your commands. Then run the same {wording.suite_command} command again.",
    )


def variables_missing(
    suite: DeclaredSuite, missing: tuple[str, ...], wording: ExamineWording
):
    names = ", ".join(missing)
    return Defect(
        f"SuiteVariablesMissing: {suite.name}",
        f"suite {suite.name} is forwarded variables from the environment of the caller, and these are not set "
        f"there: {names}. Only their names are shown; a value is never shown, recorded or printed",
        f"{_STOP} Ask the person, through the host, to set {names} in the environment that runs {wording.suite_command} "
        "(names only: never type, paste or invent a value in the conversation). Then run the same "
        f"{wording.suite_command} command again.",
    )


def program_not_started(
    suite: DeclaredSuite, program: ProgramLookup, wording: ExamineWording
):
    declaration = wording.declaration_file
    if program.status == ProgramLookup.MISSING and not ProgramLookup.is_path(
        program.word
    ):
        return Defect(
            f"InputUnreadable: suite {suite.name} starts {program.word}",
            f"the argv of suite {suite.name} starts with the program {program.word}, which is not on the PATH of "
            f"the process that builds {wording.prompt}; nothing was started to find out",
            f"Install {program.word} or put its directory on PATH, or change the first word of the argv of "
            f"suite {suite.name} in {declaration} to the path of the project's own script relative to the "
            f"repository root, commit {declaration}, then rebuild {wording.prompt}.",
        )
    path = program.word
    if program.status == ProgramLookup.NOT_EXECUTABLE:
        return Defect(
            f"InputUnreadable: suite {suite.name} starts {path}",
            f"the file {path} that suite {suite.name} starts has no execute permission; nothing was started to find out",
            f"Run chmod +x -- {shlex.quote(path)} in the candidate checkout, then rebuild {wording.prompt}.",
        )
    if program.status == ProgramLookup.ESCAPES_ROOT:
        return Defect(
            f"InputUnreadable: suite {suite.name} starts {program.word}",
            f"the file {program.word} that suite {suite.name} starts is a link that leads to {program.path}, outside the "
            "repository; nothing was started to find out",
            f"Replace the link with the real file inside the repository, or name a program on PATH as the first word of the "
            f"argv of suite {suite.name} in {declaration}, commit {declaration}, then rebuild {wording.prompt}.",
        )
    return Defect(
        f"InputUnreadable: suite {suite.name} starts {path}",
        f"suite {suite.name} starts the file {path} in the repository, and no regular file is there; nothing was "
        "started to find out",
        f"Create {path}, or change the first word of the argv of suite {suite.name} in {declaration} to a file "
        f"that exists, commit {declaration}, then rebuild {wording.prompt}.",
    )


def suite_timed_out(suite: DeclaredSuite, wording: ExamineWording):
    return Defect(
        f"SuiteTimedOut: {suite.name} did not exit within {suite.timeout.phrase}",
        f"suite {suite.name} was still running at its timeout of {suite.timeout.phrase}, so it was ended. "
        "A command that never exits, such as a server, cannot be examined: the suite verb waits for the exit and starts "
        "no server in the background. Its output so far is kept in the scratch folder of the workspace",
        f"A server must be started by the suite itself: make the suite start the server, run its checks and "
        f"stop the server before it exits, as the project's own end-to-end test does. If the suite is only "
        f"slow, raise the timeout of suite {suite.name} in {wording.declaration_file} (at most "
        f"{Timeout.MAXIMUM} seconds), commit it, then rebuild {wording.prompt}.",
    )


def probe_timed_out(name: str, timeout: Timeout, wording: ExamineWording):
    return Defect(
        f"ProbeTimedOut: {name} did not exit within {timeout.phrase}",
        f"command {name} was still running at its timeout of {timeout.phrase}, so it was ended. A command that "
        "never exits, such as a server, cannot be probed: the probe waits for the exit and starts no server in "
        "the background",
        f"A server must be started by the suite itself: declare the project's own suite that starts the server, "
        f"runs its checks and stops it, in {wording.declaration_file}, and run it with {wording.suite_command}. If the "
        f"command is only slow, raise its timeout in {wording.declaration_file} (at most {Timeout.MAXIMUM} "
        f"seconds), commit it, then rebuild {wording.prompt}.",
    )


def nothing_to_approve(suite: DeclaredSuite, wording: ExamineWording):
    return Defect(
        f"SuiteRefused: {suite.name} needs no approval",
        f"the declaration of suite {suite.name} has no approval text, so there is nothing for a person to approve",
        f"Run {wording.suite_command} --workspace W {suite.name} directly; approve only a suite whose declaration "
        "carries an approval text.",
    )


def empty_word(wording: ExamineWording):
    return Defect(
        "PartInvalid: --by",
        "the approval carries no word of the person, so it cannot be recorded",
        f"Give the person's own words as one non-empty text, for example --by 'Ale: staging funds only' on "
        f"{wording.approve_command}.",
    )


def approval_needs_a_person(wording: ExamineWording):
    return Defect(
        "SuiteApprovalRefused: no terminal",
        "an approval is the word of a person, and this command was not started from a terminal: a process without one "
        "cannot be a person at the keyboard",
        f"Run {wording.approve_command} --workspace W --suite NAME --by 'WHO: the reason' from a terminal the person "
        "is using.",
    )
