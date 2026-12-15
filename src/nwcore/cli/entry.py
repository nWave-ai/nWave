"""The generic entry point: main runs one verb of a tool from its flow file and its judges module, and returns the exit code.

main reads its arguments from the command line unless argv is given, prints the usage with no verb, refuses an unknown verb
with exit code 2, and checks that the flow and the judges module agree before any verb runs. A relative flow path is read from
the folder of the judges module, so a tool's entry file runs from any working folder. The effects come from the default
composition unless the caller passes its own EffectPorts, so a wrapper replaces any adapter without an nwcore edit.

The report is written by one guarded function (_emit): stderr first, the refusal moved to stdout when stderr cannot be written,
and no message carried when neither stream can be written. main returns the exit code the verb decided and never raises for a
stream. Capability limit, declared: a process whose stdout and stderr are both unwritable cannot be told a refusal; the exit code
is the only signal it has.
"""

from __future__ import annotations

import shlex
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.cli.default_effect_ports import default_effect_ports
from nwcore.cli.exit_report import ExitReport
from nwcore.cli.judge_table import agreed_judges
from nwcore.cli.usage import usage_text
from nwcore.cli.verb_context import VerbContext
from nwcore.cli.verb_table import VERBS
from nwcore.domain.journal.journal_not_written import JournalNotWritten
from nwcore.ports.file_access_failed import FileAccessFailed, os_reason


if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import ModuleType
    from typing import TextIO

    from nwcore.cli.effect_ports import EffectPorts


def main(
    flow_path: str,
    judges_module: ModuleType,
    argv: Sequence[str] | None = None,
    *,
    ports: EffectPorts | None = None,
    program: tuple[str, ...] | None = None,
) -> int:
    tokens = list(sys.argv[1:] if argv is None else argv)
    effects = default_effect_ports() if ports is None else ports
    command = ("python", sys.argv[0]) if program is None else program
    report = run(
        resolve_flow(flow_path, judges_module), judges_module, tokens, effects, command
    )
    _emit(report)
    return report.code


def _emit(report: ExitReport) -> None:
    """Write the report to the process streams, and never raise: a stream that cannot be written is a stream that cannot carry
    the message. The stderr text is written first. When stderr cannot be written, the same text (after the stdout text, which is
    empty for a refusal) moves to stdout; when stdout cannot be written either, the message is not carried, and the exit code
    the verb decided is still returned. Only text that exists is written, so no empty write is made to a stream. A stream write
    fails with OSError (a permission refusal, a directory, any other operating-system error) or ValueError (a closed stream)."""
    if report.stderr and not _write(sys.stderr, report.stderr):
        if _write(sys.stdout, report.stdout + report.stderr):
            return
    if report.stdout:
        _write(sys.stdout, report.stdout)


def _write(stream: TextIO, text: str) -> bool:
    """Write text to a stream and flush it; False when the stream cannot be written."""
    try:
        stream.write(text)
        stream.flush()
    except (OSError, ValueError):
        return False
    return True


def resolve_flow(flow_path: str, judges_module: ModuleType) -> str:
    """A relative flow path, read from the folder of the judges module that the tool's entry file names; an absolute one as it is."""
    path = Path(flow_path)
    origin = getattr(judges_module, "__file__", None)
    if path.is_absolute() or origin is None:
        return flow_path
    return str(Path(origin).resolve().parent / path)


def run(
    flow_path: str,
    judges_module: ModuleType,
    tokens: list[str],
    ports: EffectPorts,
    program: tuple[str, ...],
) -> ExitReport:
    """The report of one call. A file or lock operation that fails (FileAccessFailed, JournalNotWritten) is the refusal of the call:
    its WHAT, WHY and HOW, exit code 1, and nothing after it is done. Any other OSError that reaches the boundary, from any
    operation of any verb, is the same kind of refusal: the operation is not known there, so the refusal names the verb, the path
    the error names when it names one, and the operating-system error, and says the journal may or may not have changed."""
    try:
        return _run(flow_path, judges_module, tokens, ports, program)
    except (FileAccessFailed, JournalNotWritten) as failure:
        return ExitReport.refusal(failure.what, failure.why, failure.how, code=1)
    except OSError as error:
        return _unexpected_refusal(error, tokens, program)


def _unexpected_refusal(
    error: OSError, tokens: list[str], program: tuple[str, ...]
) -> ExitReport:
    verb = tokens[0] if tokens else ""
    on_path = f" on '{error.filename}'" if error.filename else ""
    what = f"the '{verb}' verb stopped at an operating-system error{on_path}: {os_reason(error)}"
    why = (
        "the verb may have written part of its change before the error (a record may be in the journal, the handoff may be "
        "stale), so the journal may or may not have changed"
    )
    how = (
        "read the journal with the read-only verb "
        f"{shlex.join([*program, 'status', '--workspace', _workspace_of(tokens)])}; run the command again only if the step "
        "is not recorded"
    )
    return ExitReport.refusal(what, why, how, code=1)


def _workspace_of(tokens: list[str]) -> str:
    """The value after --workspace in the tokens, or DIR when the verb names none."""
    for index, token in enumerate(tokens[:-1]):
        if token == "--workspace":
            return tokens[index + 1]
    return "DIR"


def _run(
    flow_path: str,
    judges_module: ModuleType,
    tokens: list[str],
    ports: EffectPorts,
    program: tuple[str, ...],
) -> ExitReport:
    """The report of one call, built from its parts: the verb it names, the flow and judges it agrees, and the verb's own report."""
    if not tokens or tokens[0] in ("-h", "--help"):
        return ExitReport.ok(usage_text(program))
    verb = tokens[0]
    if verb not in VERBS:
        return ExitReport.refusal(
            f"unknown verb '{verb}'",
            "the second mode answers only the verbs of its usage",
            f"use one of: {', '.join(VERBS)}",
            code=2,
        )
    agreed = agreed_judges(flow_path, judges_module, ports.read_file)
    if isinstance(agreed, ExitReport):
        return agreed
    context = VerbContext(
        tokens=tokens[1:],
        program=program,
        ports=ports,
        flow_path=flow_path,
        judges=agreed.value,
    )
    return VERBS[verb](context)
