"""The judges a tool's flow declares, read from its judges module, and their agreement with the flow's [[judge]] rows.

A judge is a function the judges module defines under its own name; a function it imports is not a judge. The agreement is
checked before any verb runs: a declared judge with no function, or a function no row declares, is one refusal that names it."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

from nwcore.cli.exit_report import ExitReport
from nwcore.mode.judge_names import judge_name_refusal
from nwcore.mode.kind_registry import CORE_KINDS
from nwcore.mode.mode import Mode
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from types import ModuleType

    from nwcore.engine.judge_function import JudgeFunction
    from nwcore.ports.read_file_port import ReadFilePort


def judge_functions(module: ModuleType) -> dict[str, JudgeFunction]:
    return {
        name: value
        for name, value in vars(module).items()
        if not name.startswith("_")
        and inspect.isfunction(value)
        and value.__module__ == module.__name__
    }


def agreed_judges(
    flow_path: str, module: ModuleType, reader: ReadFilePort
) -> Built[dict[str, JudgeFunction]] | ExitReport:
    """The judge functions of the module, once the flow at flow_path declares exactly those judges; otherwise the refusal."""
    read = reader.read(flow_path)
    if isinstance(read, FileUnavailable):
        return ExitReport.refusal(
            f"the flow file '{flow_path}' is not a file",
            "a tool runs the flow file it was built from, and its judges are checked against that file before any verb",
            f"give the tool a flow file at '{flow_path}', or correct the path it was built with",
        )
    parsed = Mode.parse(read.data, flow_path, CORE_KINDS)
    if isinstance(parsed, Refused):
        first = parsed.refusal.first
        return ExitReport.refusal(
            first.what, first.why, first.how or "correct the flow file named in WHAT"
        )
    functions = judge_functions(module)
    agreement = judge_name_refusal(
        frozenset(decl.id for decl in parsed.value.api.judges), frozenset(functions)
    )
    if isinstance(agreement, Refused):
        first = agreement.refusal.first
        return ExitReport.refusal(first.what, first.why, first.how or "")
    return Built(functions)
