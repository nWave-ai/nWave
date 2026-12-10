"""The shell of `nwexpress next`: it reads the run's state and the kit, asks the application for the decision, performs the reads
the decision names in their order, and prints the lines. A workspace made before the kit existed gets its warning on the error
stream first, as it always has.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from nwexpress.application.next_command import kit_warning, next_decision
from nwexpress.application.step_text import describe_step, step_params
from nwexpress.domain.interactive_mode import is_interactive
from nwexpress.domain.next_facts import NextFacts
from nwexpress.infrastructure.kit_store import KitStore
from nwexpress.infrastructure.person_answer_store import PersonAnswerStore
from nwexpress.infrastructure.request_sentences_reader import read_request_sentences
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.workspace_entry import WorkspaceEntry


def run_next(cli: Cli, state: WorkspaceEntry, request: str | None) -> int:
    workflow, workspace = state.workflow, state.workspace
    warning = kit_warning(KitStore(workspace).state())
    if warning is not None:
        print(warning, file=sys.stderr)
    decision = next_decision(
        NextFacts(
            workflow=workflow,
            records=state.journal.records,
            size=cli._declared_size(workflow, workspace),
            answers=PersonAnswerStore(workspace).read(),
            interactive=is_interactive(WorkspaceMode(workspace).read()),
        ),
        cli._how,
    )
    if decision.ready is None:
        lines = decision.lines
    else:
        step_id = decision.ready.step_id
        sentences = read_request_sentences(request, cli._how) if request else None
        projection = step_params(workflow, step_id)
        step = workflow.find(step_id)
        skills_root = KitStore(workspace).skills_root(cli._skills_in_effect())
        lines = (
            describe_step(projection, step, sentences, skills_root),
            *decision.ready.stale,
        )
    for line in lines:
        print(line)
    return 0
