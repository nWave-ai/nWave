"""The helpers every verb shares: the report of a refused call, the usage refusal, the session a read verb decides from, and the
lock an accepted read creates. Every observation and every lock goes through the ports the verb is given."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.admission import BlindParse
from nwcore.cli.exit_report import ExitReport
from nwcore.cli.journal_read import journal_records
from nwcore.cli.workflow_open import open_mode, remedy_how
from nwcore.cli.workspace_layout import JOURNAL, JOURNAL_LOCK
from nwcore.cli.workspace_shape import rerun_line, shape_check
from nwcore.ports.path_kind import PathKind
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.cli.effect_ports import EffectPorts
    from nwcore.cli.verb_context import VerbContext
    from nwcore.domain.journal.record import Record
    from nwcore.mode.mode import Mode


def refused_report(refused: Refused, rerun: str) -> ExitReport:
    first = refused.refusal.first
    return ExitReport.refusal(
        first.what, first.why, first.how or remedy_how(first.remedy, rerun)
    )


def usage_refusal(verb: str, arguments: str, program: tuple[str, ...]) -> ExitReport:
    return ExitReport.refusal(
        f"the {verb} verb is called with the wrong arguments",
        "the second mode reads only the arguments of its usage",
        f"run {shlex.join([*program, verb, *arguments.split()])} with the values it names",
        code=2,
    )


def session(
    context: VerbContext, verb: str
) -> tuple[Mode, tuple[Record, ...]] | ExitReport:
    """The mode and the journal records of a workspace: what next, status and stale decide from. The facts file is not read
    here, so a malformed handoff never stops a verb that the journal decides."""
    parsed = BlindParse(context.tokens, reserved=("workspace",))
    workspace = parsed.reserved.get("workspace")
    if parsed.step is not None or parsed.submission.problems or workspace is None:
        return usage_refusal(verb, "--workspace DIR", context.program)
    folder = Path(workspace)
    rerun = rerun_line(context.program, verb, context.tokens)
    shape = shape_check(folder, verb, rerun, context.ports)
    if shape is not None:
        return refused_report(shape, rerun)
    opened = open_mode(folder, rerun, context.ports)
    if isinstance(opened, Refused):
        return refused_report(opened, rerun)
    records = journal_records(folder, rerun, context.ports)
    if isinstance(records, Refused):
        return refused_report(records, rerun)
    accepted_read(folder, context.ports)
    return opened.value, records.value


def accepted_read(folder: Path, ports: EffectPorts) -> None:
    """An accepted read creates the journal lock, as the engine's adapter does, now that every check of the verb has passed. A
    workspace from init has the lock already, so this creates it only where a person removed it, through the lock port. A
    refused read never gets here, and a link to nothing is not replaced by a created file."""
    if ports.path_exists.kind(str(folder / JOURNAL)) in (
        PathKind.ABSENT,
        PathKind.LINK,
    ):
        return
    if ports.path_exists.kind(str(folder / JOURNAL_LOCK)) is PathKind.ABSENT:
        with ports.lock.shared(str(folder / JOURNAL_LOCK)):
            pass
