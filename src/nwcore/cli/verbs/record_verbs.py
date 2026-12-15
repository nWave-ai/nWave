"""The verbs that change a workspace: record one step, and replay the stale steps. Each runs under the handoff lock, observes and
reads the workspace through the ports, records through the engine with the flow's judges run by the engine, and writes the
facts after the engine has appended. The engine's journal reads and its append go through the same ports."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.admission import BlindParse
from nwcore.cli.exit_report import ExitReport
from nwcore.cli.handoff_read import facts
from nwcore.cli.journal_read import journal_records
from nwcore.cli.no_size_view import NoSizeView
from nwcore.cli.refusal_words import exit_code_of, refusal_id_of, replay_words, words
from nwcore.cli.verbs.common import refused_report, usage_refusal
from nwcore.cli.workflow_open import open_mode
from nwcore.cli.workspace_check import WorkspaceCheck
from nwcore.cli.workspace_layout import RECORD_WRITES
from nwcore.cli.workspace_lock import handoff_locked, journal_port, write_facts
from nwcore.cli.workspace_shape import admit_writes, rerun_line, shape_check
from nwcore.engine.judge_ownership import RunDeclaredJudges
from nwcore.engine.next_report import next_report
from nwcore.engine.record_entry import record_entry
from nwcore.engine.record_ports import RecordPorts
from nwcore.engine.record_step import record
from nwcore.engine.rejected import Rejected
from nwcore.engine.replay_outcome import ReplayOutcome
from nwcore.engine.replay_step import replay
from nwcore.engine.replay_verb import replay_report
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.cli.verb_context import VerbContext
    from nwcore.domain.journal.record import Record
    from nwcore.engine.recorded import Recorded
    from nwcore.mode.mode import Mode


def record_verb(context: VerbContext) -> ExitReport:
    if "--help" in context.tokens:
        from nwcore.cli.verbs.read_verbs import help_verb

        return help_verb(
            replace(
                context, tokens=[token for token in context.tokens if token != "--help"]
            )
        )
    entry = record_entry(context.tokens)
    if entry.step is None or entry.workspace is None:
        return usage_refusal(
            "record", "STEP --workspace DIR --NAME VALUE ...", context.program
        )
    folder = Path(entry.workspace).absolute()
    ports = context.ports
    rerun = rerun_line(context.program, "record", context.tokens)
    shape = shape_check(folder, "record", rerun, ports)
    if shape is not None:
        return refused_report(shape, rerun)
    admitted = admit_writes(folder, RECORD_WRITES, (), rerun, ports)
    if admitted is not None:
        return refused_report(admitted, rerun)
    opened = open_mode(folder, rerun, ports)
    if isinstance(opened, Refused):
        return refused_report(opened, rerun)
    mode = opened.value
    journal = journal_records(folder, rerun, ports)
    if isinstance(journal, Refused):
        return refused_report(journal, rerun)
    checked = facts(folder, rerun, ports)
    if isinstance(checked, Refused):
        return refused_report(checked, rerun)
    with handoff_locked(folder, ports):
        current = facts(folder, rerun, ports)
        if isinstance(current, Refused):
            return refused_report(current, rerun)
        recording = _ports(folder, mode, context)
        outcome = record(mode, NoSizeView(), entry.step, entry.submission, recording)
        if isinstance(outcome, Rejected):
            return ExitReport.refusal(
                *words(
                    outcome.payload,
                    mode,
                    entry.step,
                    entry.submission,
                    entry.workspace,
                    context.program,
                ),
                code=exit_code_of(outcome.payload),
                refusal_id=refusal_id_of(outcome.payload),
            )
        recorded = outcome.value
        write_facts(
            folder,
            current.value.record(recorded.record.step, recorded.record.values),
            ports,
        )
    return ExitReport.ok(
        f"recorded {recorded.record.step} revision {recorded.record.revision}\n"
        f"{_next_line(recorded)}\n"
    )


def replay_verb(context: VerbContext) -> ExitReport:
    parsed = BlindParse(context.tokens, reserved=("workspace",))
    workspace = parsed.reserved.get("workspace")
    if parsed.step is not None or parsed.submission.problems or workspace is None:
        return usage_refusal("replay", "--workspace DIR", context.program)
    rerun = rerun_line(context.program, "replay", context.tokens)
    folder = Path(workspace).absolute()
    ports = context.ports
    shape = shape_check(folder, "replay", rerun, ports)
    if shape is not None:
        return refused_report(shape, rerun)
    admitted = admit_writes(folder, RECORD_WRITES, (), rerun, ports)
    if admitted is not None:
        return refused_report(admitted, rerun)
    opened = open_mode(folder, rerun, ports)
    if isinstance(opened, Refused):
        return refused_report(opened, rerun)
    mode = opened.value
    journal = journal_records(folder, rerun, ports)
    if isinstance(journal, Refused):
        return refused_report(journal, rerun)
    checked = facts(folder, rerun, ports)
    if isinstance(checked, Refused):
        return refused_report(checked, rerun)
    with handoff_locked(folder, ports):
        current_facts = facts(folder, rerun, ports)
        if isinstance(current_facts, Refused):
            return refused_report(current_facts, rerun)
        journal = journal_records(folder, rerun, ports)
        if isinstance(journal, Refused):
            return refused_report(journal, rerun)
        recording = _ports(folder, mode, context)
        outcome = replay(mode, NoSizeView(), recording)
        if isinstance(outcome, Rejected):
            return ExitReport.refusal(
                *replay_words(outcome.payload, mode, workspace, context.program),
                code=exit_code_of(outcome.payload),
            )
        current = current_facts.value
        for result in outcome.value:
            current = current.record(result.record.step, result.record.values)
        write_facts(folder, current, ports)
        records = (*journal.value, *(result.record for result in outcome.value))
    report = replay_report(mode, outcome.value, records, ())
    lines: list[str] = []
    if report.outcome is not ReplayOutcome.REPLAYED:
        lines.append(
            "no stale step can be replayed from its kept submission"
            if report.outcome is ReplayOutcome.HELD
            else "nothing is stale: no step needs replaying"
        )
    lines += [
        f"replayed {result.record.step} revision {result.record.revision}"
        for result in report.replayed
    ]
    if report.held:
        lines.append(f"held back: {', '.join(report.held)}")
    lines.append(_next_text(mode, records))
    return ExitReport.ok("\n".join(lines) + "\n")


def _ports(folder: Path, mode: Mode, context: VerbContext) -> RecordPorts:
    """The record ports of one call: the journal of the folder, read and appended through the verb's ports; the verb's clock;
    the value check through the path-facts port; and the flow's judges run by the engine (the generic entry point always
    takes this explicit choice)."""
    return RecordPorts(
        journal=journal_port(folder, context.ports),
        clock=context.ports.clock.now,
        check=WorkspaceCheck(mode, context.ports.path_exists),
        judges=RunDeclaredJudges(context.judges),
    )


def _next_line(recorded: Recorded) -> str:
    return (
        "all steps are recorded"
        if recorded.next_step is None
        else f"next: {recorded.next_step.id}"
    )


def _next_text(mode: Mode, records: tuple[Record, ...] | list[Record]) -> str:
    step_id = next_report(mode, None, records, (), False).step_id
    return "all steps are recorded" if step_id is None else f"next: {step_id}"
