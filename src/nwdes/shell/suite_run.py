"""Filesystem and process effects of the suite verbs: look for each suite's program, run a suite, keep its output as evidence in
the workspace, and read and write the approvals the host recorded for the workspace.

The decisions (what stops a run, what is masked, what an approval covers) are nwcore's; this module reads the environment,
looks at the file system, starts the process and writes the files.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from nwcore.adapters.bounded_process import run_bounded
from nwcore.adapters.bounded_start import BoundedStart
from nwcore.adapters.process_timed_out import ProcessTimedOut
from nwcore.adapters.suite_program import look_for
from nwcore.cli.refusal import refusal_text
from nwcore.examine.suites.redaction import redact, secrets_of_suite
from nwcore.examine.suites.suite_approval import SuiteApproval
from nwcore.examine.suites.suite_ask import SuiteAsk
from nwcore.examine.workspace.layout import SCRATCH_DIRECTORY
from nwcore.examine.workspace.masking import mask_candidate
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused
from nwdes.configuration import examine_workspace
from nwdes.configuration.locations import LOCATIONS
from nwdes.shell.document_store import store_document
from nwdes.shell.examine_context import ExamineContext
from nwdes.shell.examined_workspace import ExaminedWorkspace


def look_up(root, suite, environment):
    """Where the program of a suite is, looked for on the PATH of the caller; nothing is started."""
    return look_for(str(root), suite.argv[0], environment.get("PATH", ""))


def setup_check(root, suites, environment):
    """The host setup error of every suite whose program cannot be started, or Built(None). Nothing is started."""
    return examine_workspace.suite_setup_defects(
        suites, tuple(look_up(root, suite, environment) for suite in suites)
    )


def _record_of(records, workspace):
    """The record file the prompt kept for this workspace and what it holds, or None when there is none."""
    if records is None or not Path(records).is_dir():
        return None
    for record in sorted(Path(records).glob("*.json")):
        try:
            kept = json.loads(record.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(kept, dict) and kept.get("workspace") == str(workspace):
            return record, kept
    return None


def _held(records, workspace):
    found = _record_of(records, workspace)
    return () if found is None else SuiteApproval.read(found[1].get("approvals"))


WITHHELD_REASONS = (
    "WHAT: the {stream} of suite {name} was withheld. WHY: after masking, a forwarded value could still be read in it. "
    "HOW: stop the suite printing text that joins a value, or print the value in a form the examination does not forward.\n",
    "WHAT: the {stream} of suite {name} was withheld. WHY: a forwarded value could still be read in it. "
    "HOW: stop the suite printing text that joins a value.\n",
    "WHAT: a stream of suite {name} was withheld. HOW: read the kept evidence of the run.\n",
)


def _withheld(name, stream, secrets):
    """The reason a stream is withheld, in the first wording that holds no forwarded value. Empty when none of the
    wordings is clean: the stream is then withheld with no words, and its status is still kept as evidence."""
    blobs = [os.fsencode(secret) for secret in secrets if secret]
    for template in WITHHELD_REASONS:
        text = template.format(stream=stream, name=name).encode("utf-8")
        if not any(blob in text for blob in blobs):
            return text
    return b""


def _shown(raw, secrets, root, name, stream):
    """The stream as the examiner sees it: masked, then the repository root replaced by its token, then masked once more,
    because the token is written after the values are masked and can hold one. Withheld with its reason when masking cannot
    clear it."""
    masked = redact(raw, secrets)
    if raw and not masked:
        return _withheld(name, stream, secrets)
    shown = redact(mask_candidate(masked, str(root)), secrets)
    if raw and not shown:
        return _withheld(name, stream, secrets)
    return shown


def _kept_status(wordings, secrets):
    """How a run ended, as kept evidence: the first of its wordings that holds no forwarded value, with its newline. Empty
    when no wording is clean: the outcome is then not kept (a stated limit), and no value is written."""
    blobs = [os.fsencode(secret) for secret in secrets if secret]
    for text in wordings:
        raw = (text + "\n").encode("utf-8")
        if not any(blob in raw for blob in blobs):
            return raw
    return b""


def _keep(workspace, name, stdout, stderr, status: bytes):
    """The evidence of one run, in the scratch folder of the workspace: its output, already masked, and how it ended."""
    scratch = Path(workspace) / SCRATCH_DIRECTORY
    (scratch / LOCATIONS.segment("examine.scratch.suites")).mkdir(
        parents=True, exist_ok=True
    )
    folder = scratch / LOCATIONS.segment("examine.scratch.suites")
    (folder / f"{name}.stdout").write_bytes(stdout)
    (folder / f"{name}.stderr").write_bytes(stderr)
    (folder / f"{name}.status").write_bytes(status)


def _shown_defect(defect, secrets):
    """A refusal as the examiner sees it: each of its three parts masked the way a stream is, so no forwarded value is shown
    in a refusal either. A part that masking cannot clear is shown empty."""

    def part(text):
        return redact(text.encode("utf-8"), secrets).decode("utf-8", "replace")

    return Defect(
        part(defect.what),
        part(defect.why),
        part(defect.how),
        origin=defect.origin,
        remedy=defect.remedy,
        opt_out=defect.opt_out,
    )


def _refused_shown(defects, secrets, exit_status):
    """Write a refusal of a suite run as the examiner reads it, and return its exit status. The text is the refusal renderer's
    text of each defect, its parts already masked; the whole text, with its numbering and labels, is checked against the
    forwarded values before it is written. Text that still holds a value is not written: nothing is shown, and the exit
    status says why (a stated limit)."""
    text = "".join(
        refusal_text(
            defect.what, defect.why, defect.how, opt_out=defect.opt_out, number=number
        )
        for number, defect in enumerate(defects, 1)
    )
    raw = text.encode("utf-8")
    blobs = [os.fsencode(secret) for secret in secrets if secret]
    if any(blob in raw for blob in blobs):
        raw = b""
    sys.stderr.buffer.write(raw)
    return exit_status


def _cannot_start(suite, error, secrets):
    return _refused_shown(
        (
            _shown_defect(
                Defect(
                    f"InputUnreadable: suite {suite.name} cannot start",
                    str(error),
                    "Check the first word of its argv in the declaration, then rebuild the examine prompt.",
                ),
                secrets,
            ),
        ),
        secrets,
        1,
    )


def _run(where: ExaminedWorkspace, suite, plan):
    """Start the planned suite, keep its output as evidence and show it. Returns the suite's exit status, or the refusal."""
    try:
        result = run_bounded(
            BoundedStart(
                plan.argv,
                plan.cwd,
                dict(plan.environment),
                plan.timeout.seconds,
                stdin=subprocess.DEVNULL,
            ),
            tree=True,
        )
    except OSError as error:
        return _cannot_start(suite, error, plan.secrets)
    stdout = _shown(result.stdout, plan.secrets, where.root, suite.name, "stdout")
    stderr = _shown(result.stderr, plan.secrets, where.root, suite.name, "stderr")
    if isinstance(result, ProcessTimedOut):
        status = _kept_status(
            (f"ended at its timeout of {plan.timeout.phrase}", "ended at its timeout"),
            plan.secrets,
        )
        _keep(where.workspace, suite.name, stdout, stderr, status)
        return _refused_shown(
            (_shown_defect(examine_workspace.suite_timed_out(suite), plan.secrets),),
            plan.secrets,
            2,
        )
    status = _kept_status(
        (
            f"exit {result.returncode}",
            f"status {result.returncode}",
            "exit recorded",
            "status recorded",
        ),
        plan.secrets,
    )
    _keep(where.workspace, suite.name, stdout, stderr, status)
    sys.stdout.buffer.write(stdout)
    sys.stderr.buffer.write(stderr)
    return result.returncode


def _refuse(defects, secrets):
    """A refusal of the suite verb, written as the examiner reads it. Its exit status is decided from the defects as given,
    before masking, as the examination decides a refusal."""
    status = (
        1
        if any(defect.what.startswith("InputUnreadable:") for defect in defects)
        else 2
    )
    return _refused_shown(
        tuple(_shown_defect(defect, secrets) for defect in defects), secrets, status
    )


def run_suite(where: ExaminedWorkspace, name, context: ExamineContext):
    suites = where.public.suites
    suite = next((each for each in suites if each.name == name), None)
    if suite is None:
        return _refuse(
            (
                examine_workspace.unknown_suite(
                    name, tuple(each.name for each in suites)
                ),
            ),
            (),
        )
    forwarded = secrets_of_suite(suite, context.environment)
    scratch = str(where.workspace / SCRATCH_DIRECTORY)
    planned = examine_workspace.plan_suite(
        SuiteAsk(
            suite,
            look_up(where.root, suite, context.environment),
            context.environment,
            _held(context.records, where.workspace),
            str(where.root),
            scratch,
            str(where.workspace),
        )
    )
    if isinstance(planned, Refused):
        return _refuse(planned.defects, forwarded)
    return _run(where, suite, planned.value)


def approve(where: ExaminedWorkspace, name, by, context: ExamineContext):
    if not context.interactive:
        return checked(None, (examine_workspace.approval_needs_a_person(),))
    held = _held(context.records, where.workspace)
    decided = examine_workspace.approve_suite(name, by, where.public.suites, held)
    if isinstance(decided, Refused):
        return decided
    found = _record_of(context.records, where.workspace)
    if found is None:
        return checked(
            None,
            (
                Defect(
                    f"InputUnreadable: no record of the workspace {where.workspace}",
                    "the examine prompt keeps a record of each workspace it builds, and none names this one, so there is "
                    "nowhere to keep the approval",
                    "Build the examination workspace with the examine prompt in this checkout, then approve the suite for it.",
                ),
            ),
        )
    path, kept = found
    kept["approvals"] = [approval.to_record() for approval in decided.value]
    store_document(path, json.dumps(kept).encode("utf-8"))
    sys.stdout.write(
        f"approved suite {name} for this examination workspace, on the word of: {by.strip()}\n"
    )
    return 0


def act(action, where: ExaminedWorkspace, arguments, context: ExamineContext):
    """The suite verb or the host's approve verb, after the workspace was inspected."""
    if action == "suite":
        return run_suite(where, arguments[0], context)
    return approve(where, arguments[0], arguments[1], context)
