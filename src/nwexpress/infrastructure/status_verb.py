"""The shell of `nwexpress status`: it reads the workspace's facts in the order the verb always read them, asks the application
for each decision, performs a read only when the decision names one, and prints each line as it is decided. A read that refuses
stops the lines after it, as it always has.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application import review_questions
from nwexpress.application.status_command import (
    answer_line,
    currency_names,
    mode_line,
    not_due_line,
    review_status_lines,
    step_line,
)
from nwexpress.application.workspace_lines import (
    awaiting_line,
    size_line,
    stale_line_of,
)
from nwexpress.domain.interactive_mode import is_interactive
from nwexpress.infrastructure import review_store, slice_verb
from nwexpress.infrastructure.kit_store import KitStore
from nwexpress.infrastructure.person_answer_store import PersonAnswerStore
from nwexpress.infrastructure.refactor_currency_reader import read_currency_label
from nwexpress.infrastructure.size_state import current_declaration, size_state
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.workspace_entry import WorkspaceEntry


def run_status(cli: Cli, state: WorkspaceEntry, root: Path) -> int:
    from nwcore.engine.status_report import status_report

    workspace, workflow, journal = state.workspace, state.workflow, state.journal
    lists = review_questions.lists_for_schema(state.schema)
    recorded = WorkspaceMode(workspace).read()
    print(mode_line(recorded))
    if workflow.sized:
        print(size_line(current_declaration(size_state(workspace))))
    print(KitStore(workspace).state().describe())
    for slice_line in slice_verb.status_lines(
        workspace,
        review_store.read(workspace),
        size=cli._declared_size(workflow, workspace),
        root=root,
        lists=lists,
    ):
        print(slice_line)
    size = cli._declared_size(workflow, workspace)
    answers = PersonAnswerStore(workspace).read()
    report = status_report(
        workflow,
        size,
        journal.records,
        answers,
        is_interactive(recorded),
    )
    for status in report.statuses:
        names = currency_names(status, journal.records)
        label = status.label if names is None else read_currency_label(workspace, names)
        print(step_line(status, label))
    if report.not_due:
        print(not_due_line(size, report.not_due))
    if report.pause is not None:
        print(awaiting_line(report.pause, cli._how))
    for answer in answers:
        print(answer_line(answer))
    stale = stale_line_of(workflow, journal.records)
    if stale is not None:
        print(stale)
    log = review_store.read(workspace)
    for line in review_status_lines(
        log,
        size,
        lists,
        review_questions.production_of(workspace),
    ):
        print(line)
    return 0
