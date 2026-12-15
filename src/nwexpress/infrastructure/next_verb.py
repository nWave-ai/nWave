"""The shell of `nwexpress next`: it reads the run's state and the kit, asks the application for the decision, performs the reads
the decision names in their order, and prints the lines. A workspace made before the kit existed gets its warning on the error
stream first, as it always has.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from nwexpress.application import review_questions, rework
from nwexpress.application.next_command import (
    kit_warning,
    next_decision,
    review_cycle_line,
)
from nwexpress.application.step_text import describe_step, step_params
from nwexpress.domain import review_gate
from nwexpress.domain.interactive_mode import is_interactive
from nwexpress.domain.next_facts import NextFacts
from nwexpress.domain.observed_candidate import Observed
from nwexpress.infrastructure.candidate_reader import read_candidate
from nwexpress.infrastructure.kit_store import KitStore
from nwexpress.infrastructure.person_answer_store import PersonAnswerStore
from nwexpress.infrastructure.request_sentences_reader import read_request_sentences
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.workspace_entry import WorkspaceEntry


def run_next(cli: Cli, state: WorkspaceEntry, request: str | None) -> int:
    workflow, workspace = state.workflow, state.workspace
    warning = kit_warning(KitStore(workspace).state())
    if warning is not None:
        print(warning, file=sys.stderr)
    size = cli._declared_size(workflow, workspace)
    decision = next_decision(
        NextFacts(
            workflow=workflow,
            records=state.journal.records,
            size=size,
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
        cycle = (
            review_cycle_line(
                step_id,
                size,
                workflow.size_rules,
                cli._how,
                review_holds=_review_holds(cli, state, size),
            )
            if review_gate.applies(step_id, size, workflow.size_rules)
            else None
        )
        lines = (
            describe_step(projection, step, sentences, skills_root),
            *(() if cycle is None else (cycle,)),
            *decision.ready.stale,
        )
    for line in lines:
        print(line)
    return 0


def _review_holds(cli: Cli, state: WorkspaceEntry, size: Size | None) -> bool:
    """Whether the handoff gate would accept the record now: the same question, asked with the same facts. The candidate is the one
    on disk, the log is the run's, the answers derive the review the way the close derives it, and the form findings still open are
    passed as the handoff passes them. A changed candidate is judged as it stands; the gate's prose and form carry is not repeated
    here, which only makes next print the cycle where the gate might have carried the review."""
    workspace = state.workspace
    log = cli._review_log.read(workspace)
    observed = read_candidate(state.identity.root)
    identity = observed.identity.text if isinstance(observed, Observed) else None
    size_text = None if size is None else str(size)
    lists = review_questions.lists_of_workspace(workspace)
    production = review_questions.production_of(workspace)
    derives = rework.derives_accepted(log, size_text, lists, production=production)
    form_fixes = rework.open_form_fixes(log, size_text, lists, production=production)
    refused = review_gate.unreviewed(
        log,
        identity,
        derives,
        None,
        tuple(f"{answer.question} at {answer.locator}" for answer in form_fixes),
    )
    return refused is None
