"""The shell of `nwexpress record --help`: it reads the workspace the tokens name, asks the nwcore help report which answer
applies, takes the step's projection through the command adapter, and prints the words. The decision of what is printed
is the nwcore engine's; the usage line, the hints and the warning are the shell's wording.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from nwexpress.infrastructure.workspace import Workspace


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.sizes.size_rules import SizeRules


RECORD_USAGE = (
    "usage: nwexpress record STEP --feature FEATURE --repo-root DIR "
    "(--FIELD VALUE | --item FIELD=VALUE ...)"
)


def run_record_help(
    tokens: list[str],
    describe: Callable[..., str],
    project: Callable[[Any, str], Any],
    skills_in_effect: Callable[[], Path],
    workspace_for: Callable[[str | None, str | None], Workspace | None],
    size_rules_for: Callable[[Path], SizeRules],
) -> int:
    """Prints the usage, then what the engine's help report says for the workspace and the tokens. A named step's projection
    comes from `project`, which refuses a step it cannot project; help never refuses otherwise. The skills folder is asked
    for only when a step is described, so the other answers read no configuration."""
    from nwcore.engine.help_kind import HelpKind
    from nwcore.engine.help_report import help_report
    from nwexpress.infrastructure.workflow_file import read_workflow

    print(RECORD_USAGE)
    feature = _option_value(tokens, "--feature")
    workspace = (
        workspace_for(feature, _option_value(tokens, "--repo-root"))
        if feature
        else None
    )
    initialised = workspace is not None and workspace.is_initialized()
    repo_root = _option_value(tokens, "--repo-root") or str(Path.cwd())
    mode = (
        read_workflow(workspace.schema_path, size_rules_for(Path(repo_root)))
        if initialised
        else None
    )
    report = help_report(mode, bool(feature), initialised, tokens)
    if report.kind is HelpKind.NO_DIRECTORY:
        print(
            "give --feature FEATURE --repo-root DIR to list the steps and their fields"
        )
        return 0
    if report.kind is HelpKind.NOT_INITIALISED:
        print(f"run {feature} is not initialized: run init first")
        return 0
    if report.kind is HelpKind.STEP_LIST:
        print(f"steps: {', '.join(report.ids)}")
        return 0
    if report.kind is HelpKind.UNKNOWN_STEP:
        print(f"unknown step '{report.step_id}'; steps: {', '.join(report.ids)}")
        return 0
    projection = project(mode, report.step.id)
    print(
        describe(
            projection,
            report.step,
            None,
            _skills_root_or_none(workspace, skills_in_effect),
        )
    )
    return 0


def _option_value(tokens: list[str], option: str) -> str | None:
    if option in tokens and tokens.index(option) + 1 < len(tokens):
        return tokens[tokens.index(option) + 1]
    return None


def _skills_root_or_none(
    workspace: Workspace, skills_in_effect: Callable[[], Path]
) -> Path | None:
    """The skill folder the help names, or None with a warning when the kit record cannot be read: help never refuses."""
    from nwexpress.domain.refusal import Refusal
    from nwexpress.infrastructure.kit_store import KitStore

    try:
        return KitStore(workspace).skills_root(skills_in_effect())
    except Refusal as refusal:
        print(f"WARNING: skill paths are not shown: {refusal.what}", file=sys.stderr)
        return None
