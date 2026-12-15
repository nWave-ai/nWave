"""The record edge of nwexpress: it hands a step answer and the replay of the stale steps to the nwcore record engine, and
renders the refusals the engine decides. A record that replays runs its stale steps inside the same journal lock.

The engine owns the preconditions, the admission, the one Record and its append under the lock, and the replay batch.
The check body, which decides the values of a step, is LegacyChecks, the one check the engine calls.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.engine.judge_ownership import RunDeclaredJudges
from nwcore.engine.judged_refusal import JudgedRefusal
from nwcore.engine.judges_not_verified import JudgesNotVerified
from nwcore.engine.record_ports import RecordPorts
from nwcore.engine.record_step import record as record_step
from nwcore.engine.rejected import Rejected
from nwcore.engine.replay_refused import ReplayRefused
from nwcore.engine.replay_step import replay as replay_step
from nwcore.engine.replay_step import replay_in, stale_what
from nwcore.mode import RunMode
from nwexpress.application.how_line import HowLine
from nwexpress.application.legacy_checks import (
    LegacyChecks,
    declared_judges,
    judged_refusal,
    unverified_refusal,
)
from nwexpress.application.record_how import RecordHow
from nwexpress.application.record_refusals import RecordRefusals
from nwexpress.application.workspace_record_view import WorkspaceRecordView
from nwexpress.domain.refusal import Refusal
from nwexpress.infrastructure import command_bound_tiers
from nwexpress.infrastructure.command_limit import catalog_command_bound
from nwexpress.infrastructure.run_journal import run_journal
from nwexpress.infrastructure.schema_floors import floors_of_workspace
from nwexpress.infrastructure.size_state import current_declaration, size_state
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.admission import Submission
    from nwcore.domain.journal.record import Record
    from nwcore.engine.recorded import Recorded
    from nwcore.engine.replay_step import Translate
    from nwcore.mode import Mode
    from nwexpress.application.prose_carry_port import ProseCarryPort
    from nwexpress.application.review_log_port import ReviewLogPort
    from nwexpress.domain.slice_plan import SlicePlan
    from nwexpress.infrastructure.workspace import Workspace


def _clock() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _kept_sentence(record: Record) -> str:
    return f"'{record.step}' revision {record.revision} is kept"


def _stale_sentence(step_id: str, what: str) -> str:
    return f"stale step '{step_id}' could not be replayed: {what}"


class Recorder:
    def __init__(  # noqa: PLR0913, PLR0917 - the recorder's ports are each a declared collaborator
        self,
        workspace: Workspace,
        workflow: Mode,
        how: HowLine,
        review_log: ReviewLogPort,
        plan_of: Callable[[Workspace], SlicePlan | None],
        carry: ProseCarryPort,
    ) -> None:
        self._review_log = review_log
        self._carry = carry
        self._replay_checks: list[LegacyChecks] = []
        self._workspace = workspace
        self._plan_of = plan_of
        self._workflow = workflow
        self._journal = run_journal(workspace)
        self._how = how
        declaration = current_declaration(size_state(workspace))
        size = declaration.size if workflow.sized and declaration is not None else None
        interactive = WorkspaceMode(workspace).read() == RunMode.INTERACTIVE
        self._view = WorkspaceRecordView(
            workspace, workflow, size, review_log, interactive=interactive
        )
        self._refusals = RecordRefusals(workspace.directory, workflow, self._how)

    def record(self, step_id: str, submission: Submission, root: Path) -> Recorded:
        check = self._legacy_checks(root)
        ports = self._ports(check)
        try:
            result = record_step(
                self._workflow,
                self._view,
                step_id,
                submission,
                ports,
                settle=lambda session, recorded: replay_in(
                    session,
                    self._workflow,
                    self._view,
                    self._replay_ports(root),
                    after=recorded.record,
                    translate=self._translator(root, recorded.record),
                ),
            )
        except Refusal as refusal:
            raise self._with_how(refusal, step_id, submission, root) from None
        if isinstance(result, Rejected):
            # A replay that refused comes after the record itself was kept, so the carry its check decided is kept too.
            if isinstance(result.payload, ReplayRefused):
                self._keep_carries((check,))
            raise self._record_refusal(result.payload, step_id, submission, root)
        self._keep_carries((check, *self._replay_checks))
        return result.value

    def replay(self, root: Path) -> tuple[Recorded, ...]:
        """Record again every stale step from the submission its latest record kept, under the journal lock."""
        result = replay_step(
            self._workflow,
            self._view,
            self._replay_ports(root),
            translate=self._translator(root, None),
        )
        if isinstance(result, Rejected):
            raise self._replay_refusal(result.payload, root)
        self._keep_carries(tuple(self._replay_checks))
        return result.value

    def _replay_ports(self, root: Path) -> RecordPorts:
        check = self._legacy_checks(root, replaying=True)
        self._replay_checks.append(check)
        return self._ports(check)

    def _keep_carries(self, checks: tuple[LegacyChecks, ...]) -> None:
        """Writes to the review log each carry the kept records relied on, one line per pair of accepted and observed candidate:
        the log is the proof of why a review held for a candidate nobody reviewed, so it is written once the record is kept,
        under the same lock as every other writer of the review log."""
        if not any(check.carried for check in checks):
            return
        with self._journal.exclusive():
            log = self._review_log.read(self._workspace)
            known = {(carried.accepted, carried.observed) for carried in log.carries}
            seq = log.next_seq
            for check in checks:
                for carried in check.carried:
                    pair = (carried.accepted, carried.observed)
                    if pair in known:
                        continue
                    known.add(pair)
                    self._review_log.append(
                        self._workspace,
                        replace(carried, seq=seq, recorded_at=_clock()),
                    )
                    seq += 1

    def _legacy_checks(self, root: Path, *, replaying: bool = False) -> LegacyChecks:
        limit = catalog_command_bound()
        home = Path.home()
        bound = command_bound_tiers.effective(root, home, limit)
        return LegacyChecks(
            self._workspace,
            self._workflow,
            self._view.size,
            partial(self._plan_of, self._workspace),
            root,
            bound,
            limit,
            floors_of_workspace(self._workspace),
            self._how,
            home,
            self._carry,
            _clock,
            replaying=replaying,
        )

    def _ports(self, check: LegacyChecks) -> RecordPorts:
        return RecordPorts(
            journal=self._journal,
            clock=_clock,
            check=check,
            judges=RunDeclaredJudges(declared_judges()),
        )

    def _translator(self, root: Path, after: Record | None) -> Translate:
        """The translator of the errors raised inside a replayed step. A refusal is worded as the stale step it stops,
        with the record it follows when a record triggered the replay. Any other error is returned as it is, so it
        reaches the caller unchanged, as the batch has always let it."""

        def translate(
            error: Exception, step_id: str, submission: Submission
        ) -> Exception:
            if not isinstance(error, Refusal):
                return error
            return self._stale_refusal(error, step_id, submission, root, after)

        return translate

    def _record_refusal(
        self, payload: object, step_id: str, submission: Submission, root: Path
    ) -> Refusal:
        if isinstance(payload, ReplayRefused):
            return self._replay_refusal(payload, root)
        refusal = self._refusals.of(_as_refusal(payload), self._workflow.find(step_id))
        return self._with_how(refusal, step_id, submission, root)

    def _replay_refusal(self, payload: object, root: Path) -> Refusal:
        if not isinstance(payload, ReplayRefused):
            return self._refusals.of(_as_refusal(payload), None)
        refusal = self._refusals.of(
            _as_refusal(payload.payload), self._workflow.find(payload.step_id)
        )
        return self._stale_refusal(
            refusal, payload.step_id, payload.submission, root, payload.after
        )

    def _stale_refusal(
        self,
        refusal: Refusal,
        step_id: str,
        submission: Submission,
        root: Path,
        after: Record | None,
    ) -> Refusal:
        wrapped = self._with_how(refusal, step_id, submission, root)
        return wrapped.with_what(
            stale_what(
                step_id, refusal.what, after, kept=_kept_sentence, stale=_stale_sentence
            )
        )

    def _with_how(
        self, refusal: Refusal, step_id: str, submission: Submission, root: Path
    ) -> Refusal:
        if refusal.how is not None:
            return refusal
        step = self._workflow.find(step_id)
        if step is None:
            return refusal.with_how(self._next_how())
        writer = RecordHow(
            self._how,
            self._workspace.directory,
            root,
            floors_of_workspace(self._workspace),
        )
        example = writer.example_for(step, submission, refusal)
        wrapped = refusal.with_how(writer.for_refusal(step, submission, refusal))
        if example is None:
            return wrapped
        return wrapped.with_why(f"{refusal.why}; example: {example}")

    def _next_how(self) -> str:
        return self._how.command("next", *self._how.run_args())


def _as_refusal(payload: object) -> object:
    """The refusal of a judge the engine's judge loop decided, worded as nwexpress words its own judges; any other payload unchanged."""
    match payload:
        case JudgedRefusal(found=found):
            return judged_refusal(found)
        case JudgesNotVerified(step_id=step_id, missing=missing):
            return unverified_refusal(step_id, missing)
        case _:
            return payload
