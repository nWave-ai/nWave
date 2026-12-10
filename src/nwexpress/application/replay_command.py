"""The shell of `nwexpress replay`: it admits the root, runs the replay through the recorder that composes the legacy checks,
reads the journal and the reopened steps, asks the nwcore replay report what remains stale, and prints the words.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.engine.replay_outcome import ReplayOutcome
from nwcore.engine.replay_verb import replay_report
from nwexpress.application.record_print import (
    print_block,
    print_held,
    print_next,
)
from nwexpress.application.recorder import Recorder
from nwexpress.infrastructure.run_journal import run_journal


_NONE_WORDS = {
    ReplayOutcome.HELD: "no stale step can be replayed from its kept submission",
    ReplayOutcome.EMPTY: "nothing is stale: no step needs replaying",
}


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.mode import Mode
    from nwexpress.infrastructure.workspace import Workspace


def run_replay(
    cli: object,
    workspace: Workspace,
    root_option: str | None,
    workflow: Mode,
    journal: Journal,
) -> int:
    """One replay call through the command line adapter `cli`, which supplies the root admission, the declared size and the how line."""
    root = Path(root_option).resolve() if root_option else Path.cwd()
    cli._admit_root(root, "replay", workspace)
    replayed = Recorder(
        workspace,
        workflow,
        cli._how,
        cli._review_log,
        cli._slice_plan_of,
        cli._prose_carry,
    ).replay(root)
    after = run_journal(workspace).snapshot()
    report = replay_report(workflow, replayed, after.records, frozenset())
    if report.outcome is not ReplayOutcome.REPLAYED:
        print(_NONE_WORDS[report.outcome])
        print_held(report.held)
        from nwcore.handoff import HandoffView

        view = HandoffView.fold(
            workflow, cli._declared_size(workflow, workspace), journal.records
        )
        next_step = view.next()
        print_block(
            None if next_step is None else workflow.find(next_step),
            view.remaining(),
            workspace,
            cli._how,
        )
        return 0
    for result in report.replayed:
        print(f"replayed {result.record.step} revision {result.record.revision}")
        for warning in result.warnings:
            print(f"WARNING: {warning}", file=sys.stderr)
    print_held(report.held)
    print_next(report.replayed[-1], workspace, cli._how)
    return 0
