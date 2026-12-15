"""The shell of `nwexpress slice` and of the slice lines of `nwexpress status`.

It reads the request, the recorded plan, the observed candidate and the review log, asks the application for each decision,
writes the plan the decision returns, and prints the lines. The reads and the write of `slice next` happen under the journal lock,
as they always did; every refusal is decided before the write.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.application import review_questions, rework, slice_command
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.unreadable_candidate import Unreadable
from nwexpress.infrastructure import slice_state
from nwexpress.infrastructure.candidate_reader import read_candidate
from nwexpress.infrastructure.run_journal import run_journal


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.domain.sizes.size_rules import SizeRules
    from nwcore.review.question_list import QuestionList
    from nwcore.review.review_log import ReviewLog
    from nwexpress.application.review_log_port import ReviewLogPort
    from nwexpress.infrastructure.workspace import Workspace


def run_slice(cli, arguments, workspace: Workspace, workflow) -> int:
    if arguments.slice_command == "next":
        root = Path(arguments.root).resolve() if arguments.root else Path.cwd()
        return run_next(
            workspace,
            root,
            cli._declared_size(workflow, workspace),
            cli._review_log,
            workflow.size_rules,
        )
    return run_plan(arguments.request, workspace)


def run_plan(request_file: str | None, workspace: Workspace) -> int:
    request = slice_command.require_request(request_file)
    titles = _titles(request)
    with run_journal(workspace).exclusive():
        plan, lines = slice_command.plan_decision(
            request, titles, slice_state.read(workspace)
        )
        if plan is not None:
            slice_state.write(workspace, plan)
    for line in lines:
        print(line)
    return 0


def run_next(
    workspace: Workspace,
    root: Path,
    size: Size | None,
    review_log: ReviewLogPort,
    rules: SizeRules,
) -> int:
    """Starts the next slice once the slice in force holds an accepted verdict for the candidate checked out now.

    Every refusal is decided before anything is written, under the journal lock. Steps are not scoped per slice (see
    docs/feature/slice-next-slice-delta/nwexpress/promises.md, DEC2): the next slice re-records the steps it needs.
    """
    with run_journal(workspace).exclusive():
        plan = slice_command.advance_target(slice_state.read(workspace))
        observed = read_candidate(root)
        identity = slice_command.readable_identity(
            observed if isinstance(observed, Unreadable) else observed.identity
        )
        log = rework.read_log(review_log, workspace)
        derives = derives_accepted(workspace, log, size)
        advanced, lines = slice_command.next_decision(
            plan, identity, log, derives, rules.reviewed_per_slice(size)
        )
        slice_state.write(workspace, advanced)
    for line in lines:
        print(line)
    return 0


def declare_for_size(request_file: str, size: Size, workspace: Workspace) -> None:
    """Declares the slices of the request for the size that work set declares; a size S change is one slice.

    The request is read and checked before anything is written. The slices are recorded by run_plan, so declaring the same
    slices again is reported as already recorded, and a refusal of the size after the plan leaves a rerun able to finish.
    """
    titles = _titles(request_file)
    refusal = slice_command.size_slice_refusal(size, titles)
    if refusal is not None:
        raise refusal
    run_plan(request_file, workspace)


def status_lines(
    workspace: Workspace,
    log: ReviewLog,
    *,
    size: Size | None,
    root: Path,
    lists: tuple[QuestionList, ...],
) -> tuple[str, ...]:
    """The slice lines the status prints; () for a delivery that declares no plan. The reads are made here, the decision is
    slice_command.status_lines."""
    plan = slice_state.read(workspace)
    if plan is None:
        return ()
    observed = read_candidate(root)
    identity = None if isinstance(observed, Unreadable) else observed.identity
    derives = derives_accepted(workspace, log, size, lists)
    return slice_command.status_lines(plan, log, identity, derives)


def derives_accepted(
    workspace: Workspace,
    log: ReviewLog,
    size: Size | None,
    lists: tuple[QuestionList, ...] | None = None,
) -> bool:
    return rework.derives_accepted(
        log,
        None if size is None else str(size),
        review_questions.lists_of_workspace(workspace) if lists is None else lists,
        production=review_questions.production_of(workspace),
    )


def _titles(request_file: str) -> tuple[str, ...]:
    return slice_command.plan_titles(_read_request(request_file))


def _read_request(file: str) -> str:
    try:
        return Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Refusal(
            what=f"InputUnreadable: the request {file} cannot be read: {error}",
            why="the slices of the delivery are declared in the request file given to slice plan",
            how=slice_command.PLAN_COMMAND,
            refusal_id=RefusalId.INPUT_UNREADABLE,
        ) from None
