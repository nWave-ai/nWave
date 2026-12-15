"""The shell of `nwexpress record STEP`: it reads the command-line tokens through the nwcore record entry, resolves the
workspace and the root, admits them, runs the record and prints the words. The argument reading is nwcore's; the
refusal wording, the admission and the printing are the shell's.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.admission import BlindParse
from nwexpress.application.record_print import (
    print_next,
    print_stale_names,
)
from nwexpress.application.recorder import Recorder
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.workflow_file import read_workflow


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from nwcore.admission import Submission
    from nwcore.domain.sizes.size_rules import SizeRules


@dataclass(frozen=True)
class _RecordEntry:
    step: str | None
    submission: Submission
    feature: str | None
    repo_root: str | None


def _record_entry(tokens: Sequence[str]) -> _RecordEntry:
    """The record tokens of one call: the step id, the reserved --feature and --repo-root, and the fields."""
    arguments = BlindParse(list(tokens), reserved=("feature", "repo-root"))
    return _RecordEntry(
        step=arguments.step,
        submission=arguments.submission,
        feature=arguments.reserved.get("feature"),
        repo_root=arguments.reserved.get("repo-root"),
    )


def run_record(
    cli: object,
    tokens: Sequence[str],
    size_rules_for: Callable[[Path], SizeRules],
) -> int:
    """One record call through the command line adapter `cli`, which supplies the workspace lookup, the admission and the refusal how line."""
    entry = _record_entry(tokens)
    identity = cli._bind_run(entry.feature, entry.repo_root)
    cli.admit_lane(identity, "record")
    root = (
        identity.root
    )  # resolved before the workspace is read: an unlocatable run is refused first
    workspace = cli._initialized(identity)
    if entry.step is None:
        raise Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what="record needs a step id as its first argument",
            why="a record is one named step with its fields",
            how=cli._how.command("next", *cli._how.run_args()),
        )
    cli._admit_root(root, "record", workspace)
    workflow = read_workflow(workspace.schema_path, size_rules_for(root))
    result = Recorder(
        workspace,
        workflow,
        cli._how,
        cli._review_log,
        cli._slice_plan_of,
        cli._prose_carry,
    ).record(entry.step, entry.submission, root)
    print(f"recorded {result.record.step} revision {result.record.revision}")
    for warning in result.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    print_stale_names(result.stale)
    for replayed in result.replayed:
        print(f"replayed {replayed.record.step} revision {replayed.record.revision}")
        for warning in replayed.warnings:
            print(f"WARNING: {warning}", file=sys.stderr)
    last = result.replayed[-1] if result.replayed else result
    print_next(last, workspace, cli._how)
    return 0
