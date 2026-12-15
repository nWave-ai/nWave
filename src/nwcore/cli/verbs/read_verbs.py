"""The verbs that read a workspace and print from it: next, status, stale, brief, prompt and help. Each decides with the engine's
functions over the journal and the facts; this module observes and reads the files through the ports and prints what the
engine returns."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import TYPE_CHECKING, Any

from nwcore.admission import BlindParse
from nwcore.cli.exit_report import ExitReport
from nwcore.cli.handoff_read import facts, read_text
from nwcore.cli.journal_read import journal_records
from nwcore.cli.usage import usage_text
from nwcore.cli.verbs.common import (
    accepted_read,
    refused_report,
    session,
    usage_refusal,
)
from nwcore.cli.workflow_open import open_mode
from nwcore.cli.workspace_layout import REQUEST_WHY, SCHEMA, TEMPLATE_WHY, TEMPLATES
from nwcore.cli.workspace_shape import kind_refusal, rerun_line, shape_check
from nwcore.engine.brief_report import brief_report
from nwcore.engine.help_kind import HelpKind
from nwcore.engine.help_report import help_report
from nwcore.engine.next_report import next_report
from nwcore.engine.ports import ReviewState
from nwcore.engine.prompt_route import prompt_route
from nwcore.engine.run_kind import RunKind
from nwcore.engine.status_report import status_report
from nwcore.engine.verbs import stale_of
from nwcore.handoff.handoff_view import HandoffView
from nwcore.params import params
from nwcore.ports.path_exists_port import PathKind
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.cli.verb_context import VerbContext
    from nwcore.mode.mode import Mode


def next_verb(context: VerbContext) -> ExitReport:
    found = session(context, "next")
    if isinstance(found, ExitReport):
        return found
    mode, records = found
    report = next_report(mode, None, records, (), False)
    if report.kind is RunKind.READY and report.step_id is not None:
        return ExitReport.ok(
            f"next: {report.step_id}\n{params(mode, report.step_id, None).value.usage}"
        )
    if report.kind is RunKind.COMPLETE:
        return ExitReport.ok("all steps are recorded\n")
    return ExitReport.ok(f"blocked: {', '.join(report.remaining)} still to record\n")


def status_verb(context: VerbContext) -> ExitReport:
    found = session(context, "status")
    if isinstance(found, ExitReport):
        return found
    mode, records = found
    lines = [
        f"{status.step_id} revisions={status.revisions} {'recorded' if status.revisions else 'pending'}\n"
        for status in status_report(mode, None, records, (), False).statuses
    ]
    return ExitReport.ok("".join(lines))


def stale_verb(context: VerbContext) -> ExitReport:
    found = session(context, "stale")
    if isinstance(found, ExitReport):
        return found
    mode, records = found
    stale = stale_of(mode, records, ReviewState(reopened=frozenset()))
    if not stale:
        return ExitReport.ok("nothing is stale\n")
    return ExitReport.ok(f"stale: {', '.join(stale)}\n")


def brief_verb(context: VerbContext) -> ExitReport:
    parsed = BlindParse(context.tokens, reserved=("workspace",))
    workspace = parsed.reserved.get("workspace")
    if parsed.step is not None or parsed.submission.problems or workspace is None:
        return usage_refusal("brief", "--workspace DIR", context.program)
    folder = Path(workspace)
    rerun = rerun_line(context.program, "brief", context.tokens)
    shape = shape_check(folder, "brief", rerun, context.ports)
    if shape is not None:
        return refused_report(shape, rerun)
    opened = open_mode(folder, rerun, context.ports)
    if isinstance(opened, Refused):
        return refused_report(opened, rerun)
    mode = opened.value
    read = facts(folder, rerun, context.ports)
    if isinstance(read, Refused):
        return refused_report(read, rerun)
    if not mode.api.documents:
        return ExitReport.refusal(
            "the mode declares no document to brief",
            "brief renders the document a mode declares, and this mode declares none",
            "add a [[document]] table to the workflow file",
        )
    document = mode.api.documents[0]
    steps = tuple(
        (step.id, step.title, tuple(field.name for field in step.fields))
        for step in (mode.find(step_id) for step_id in document.consumes)
        if step is not None
    )
    report = brief_report(document.id, steps, read.value.values, read.value.revisions)
    lines = [f"# {report.document_id}", ""]
    for section in report.sections:
        lines.append(f"## {section.step_id}: {section.title}")
        if not section.recorded:
            lines.append("- not recorded yet")
        elif not section.parameters:
            lines.append("- recorded, with no parameter")
        lines += [f"- {name}: {_text(value)}" for name, value in section.parameters]
        lines.append("")
    return ExitReport.ok("\n".join(lines))


def prompt_verb(context: VerbContext) -> ExitReport:
    parsed = BlindParse(context.tokens, reserved=("workspace", "request"))
    workspace = parsed.reserved.get("workspace")
    request_file = parsed.reserved.get("request")
    if (
        parsed.step is not None
        or parsed.submission.problems
        or workspace is None
        or request_file is None
    ):
        return usage_refusal(
            "prompt", "--workspace DIR --request FILE", context.program
        )
    folder = Path(workspace)
    ports = context.ports
    rerun = rerun_line(context.program, "prompt", context.tokens)
    shape = shape_check(folder, "prompt", rerun, ports)
    if shape is not None:
        return refused_report(shape, rerun)
    opened = open_mode(folder, rerun, ports)
    if isinstance(opened, Refused):
        return refused_report(opened, rerun)
    mode = opened.value
    wrong = kind_refusal(Path(request_file), "file", rerun, ports)
    if wrong is not None:
        return refused_report(wrong, rerun)
    if ports.path_exists.kind(request_file) is not PathKind.FILE:
        return ExitReport.refusal(
            f"the request file '{request_file}' is not a file",
            "a prompt binds the request text the file holds",
            "give the path of the request file with --request",
        )
    request = read_text(
        Path(request_file),
        f"the request file '{request_file}'",
        REQUEST_WHY,
        rerun,
        ports,
    )
    if isinstance(request, Refused):
        return refused_report(request, rerun)
    texts: dict[str, str] = {}
    for template in mode.api.templates:
        path = folder / TEMPLATES / (template.file or "")
        if (
            template.file is None
            or ports.path_exists.kind(str(path)) is not PathKind.FILE
        ):
            continue
        text = read_text(
            path,
            f"the template file '{template.file}' of template '{template.id}'",
            TEMPLATE_WHY,
            rerun,
            ports,
        )
        if isinstance(text, Refused):
            return refused_report(text, rerun)
        texts[template.id] = text.value
    journal = journal_records(folder, rerun, ports)
    if isinstance(journal, Refused):
        return refused_report(journal, rerun)
    handoff = HandoffView.fold(mode, None, journal.value, frozenset())
    read = facts(folder, rerun, ports)
    if isinstance(read, Refused):
        return refused_report(read, rerun)
    bound = prompt_route(
        mode,
        handoff,
        texts,
        request.value,
        read.value.values,
        lambda step_id: _field_block(mode, step_id),
    )
    if isinstance(bound, Refused):
        return refused_report(bound, rerun)
    accepted_read(folder, ports)
    return ExitReport.ok(bound.value)


def help_verb(context: VerbContext) -> ExitReport:
    parsed = BlindParse(context.tokens, reserved=("workspace",))
    workspace = parsed.reserved.get("workspace")
    rerun = rerun_line(context.program, "help", context.tokens)
    folder = Path(workspace) if workspace is not None else None
    if folder is not None:
        shape = shape_check(folder, "help", rerun, context.ports)
        if shape is not None:
            return refused_report(shape, rerun)
    initialised = folder is not None and (
        context.ports.path_exists.kind(str(folder / SCHEMA)) is PathKind.FILE
    )
    mode: Mode | None = None
    if folder is not None and initialised:
        opened = open_mode(folder, rerun, context.ports)
        if isinstance(opened, Refused):
            return refused_report(opened, rerun)
        mode = opened.value
    report = help_report(
        mode, folder is not None, initialised, [parsed.step] if parsed.step else []
    )
    if report.kind is HelpKind.NO_DIRECTORY:
        return ExitReport.ok(usage_text(context.program))
    if report.kind is HelpKind.NOT_INITIALISED:
        return ExitReport.refusal(
            f"'{workspace}' is not an initialised workspace",
            "help reads the steps of the workflow the workspace holds, and an uninitialised folder holds none",
            f"run init --schema FILE --workspace {shlex.quote(str(workspace))} first",
        )
    if report.kind is HelpKind.STEP_LIST:
        return ExitReport.ok("\n".join(report.ids) + "\n")
    if report.kind is HelpKind.UNKNOWN_STEP:
        return ExitReport.refusal(
            f"the mode declares no step '{report.step_id}'",
            "help names one of the steps the workflow declares",
            f"use one of: {', '.join(report.ids)}",
        )
    return ExitReport.ok(params(mode, report.step_id, None).value.usage)  # type: ignore[arg-type]


def _text(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(value)
    return "" if value is None else str(value)


def _field_block(mode: Mode, step_id: str) -> tuple[str, ...]:
    """The field lines the help prints for a step: the parameter declaration the prompt reads, the same one as the help."""
    projected = params(mode, step_id, None)
    return projected.value.field_block if isinstance(projected, Built) else ()
