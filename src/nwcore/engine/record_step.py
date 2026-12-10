"""Records one step answer: the preconditions in their pinned order, the admission, the one check, the one Record built,
and its append, all under the journal lock. A step that replays runs its follow-up inside the same lock.

record takes the lock and releases it when it returns or refuses. record_in works inside a lock its caller holds, for
the follow-up of a replay. Neither reads a file other than through the ports and the view.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from nwcore.admission import admit
from nwcore.domain.journal.journal_changed import JournalChanged
from nwcore.domain.journal.journal_not_confirmed import JournalNotConfirmed
from nwcore.domain.journal.journal_not_written import JournalNotWritten
from nwcore.domain.journal.journal_unreadable import JournalUnreadable
from nwcore.domain.journal.journal_without_final_newline import (
    JournalWithoutFinalNewline,
)
from nwcore.domain.journal.record import Record
from nwcore.engine.declaration_of import declaration_of
from nwcore.engine.inadmissible_record import InadmissibleRecord
from nwcore.engine.judge_ownership import CheckOwnsJudges, RunDeclaredJudges
from nwcore.engine.judge_run import run_judges
from nwcore.engine.judged_refusal import JudgedRefusal
from nwcore.engine.judges_not_verified import JudgesNotVerified
from nwcore.engine.malformed_submission import MalformedSubmission
from nwcore.engine.preconditions import first_refusal
from nwcore.engine.recorded import Recorded
from nwcore.engine.rejected import Rejected
from nwcore.engine.unknown_step import UnknownStep
from nwcore.handoff.handoff_view import HandoffView
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.admission import Submission
    from nwcore.engine.record_ports import RecordPorts
    from nwcore.engine.record_view import RecordView
    from nwcore.mode import Mode, StepSpec
    from nwcore.ports.journal.journal_session_port import JournalSessionPort


def record(  # noqa: PLR0913 - the decision reads the mode, the view, the step, the submission and the ports; settle is the follow-up
    mode: Mode,
    view: RecordView,
    step_id: str,
    submission: Submission,
    ports: RecordPorts,
    *,
    settle: Callable[[JournalSessionPort, Recorded], tuple[Recorded, ...] | Rejected]
    | None = None,
) -> Built[Recorded] | Rejected:
    """Record the step under the journal lock. A step that replays runs settle inside the same lock, after the append.
    Its replayed records are returned as the replayed records of the result; its refusal is returned as the refusal of
    the record, which stays appended."""
    with ports.journal.exclusive() as session:
        result = record_in(session, mode, view, step_id, submission, ports)
        if isinstance(result, Rejected) or settle is None:
            return result
        step = mode.find(step_id)
        if step is None or not step.replay:
            return result
        replayed = settle(session, result.value)
        if isinstance(replayed, Rejected):
            return replayed
        return Built(replace(result.value, replayed=tuple(replayed)))


def record_in(  # noqa: PLR0913, PLR0917 - the same six values as record, read inside the lock a caller already holds
    session: JournalSessionPort,
    mode: Mode,
    view: RecordView,
    step_id: str,
    submission: Submission,
    ports: RecordPorts,
) -> Built[Recorded] | Rejected:
    """Decide and append one record inside a lock the caller holds: the refusal of the first precondition that holds,
    or the admission, the check, the one Record and its append."""
    step = mode.find(step_id)
    if step is None:
        return Rejected(UnknownStep(step_id))
    if submission.problems:
        return Rejected(MalformedSubmission(step_id, submission.problems[0], step.help))
    try:
        journal, digest = session.read()
    except JournalUnreadable as refusal:
        return Rejected(refusal)
    log = view.review()
    refusal = first_refusal(mode, view, step, journal)
    if refusal is not None:
        return Rejected(refusal)
    admitted = admit(submission, declaration_of(step))
    if isinstance(admitted, Refused):
        return Rejected(InadmissibleRecord(admitted.refusal))
    checked = ports.check.run(step, admitted.value, journal, log)
    if isinstance(checked, Rejected):
        return checked
    judged = _judged(mode, step, admitted.value, ports.judges)
    if isinstance(judged, Rejected):
        return judged
    if judged is not None:
        return Rejected(JudgedRefusal(judged))
    decided = checked.value
    record = Record(
        seq=len(journal.records) + 1,
        step=step.id,
        revision=journal.revisions(step.id) + 1,
        recorded_at=ports.clock(),
        values=decided.values,
        given=submission.given(),
    )
    try:
        session.append(record, digest)
    except (
        JournalWithoutFinalNewline,
        JournalNotWritten,
        JournalUnreadable,
        JournalChanged,
    ) as refusal:
        return Rejected(refusal)
    confirmed = _confirmed(session, record)
    if confirmed is not None:
        return confirmed
    after = journal.appended(record)
    progress = HandoffView.fold(
        mode, view.size, after.records, view.reopened(after, log)
    )
    next_id = progress.next()
    return Built(
        Recorded(
            record=record,
            next_step=None if next_id is None else mode.find(next_id),
            remaining=progress.remaining(),
            warnings=decided.warnings,
            stale=progress.stale(),
        )
    )


def _confirmed(session: JournalSessionPort, record: Record) -> Rejected | None:
    """The read-back of an append: a fresh snapshot through the same read path must end with the entry just written. When it
    does not, or cannot be read, the write is not confirmed and nothing more is appended (could-not-verify)."""
    written = f"seq {record.seq} and revision {record.revision}"
    try:
        records = session.snapshot().records
    except JournalUnreadable as error:
        return Rejected(
            JournalNotConfirmed(
                record.step,
                written,
                f"a journal that cannot be read back ({error.reason})",
            )
        )
    if records and _same_entry(records[-1], record):
        return None
    found = (
        "an empty journal"
        if not records
        else f"seq {records[-1].seq} and revision {records[-1].revision}"
    )
    return Rejected(JournalNotConfirmed(record.step, written, found))


def _same_entry(first: Record, second: Record) -> bool:
    """Whether two records are the same journal entry, equal once each is written as JSON and read back."""
    return _as_json(first.to_dict()) == _as_json(second.to_dict())


def _as_json(data: dict[str, object]) -> object:
    return json.loads(json.dumps(data, sort_keys=True))


def _judged(
    mode: Mode, step: StepSpec, admitted: Mapping[str, Any], owner: object
) -> tuple[tuple[Any, Any], ...] | Rejected | None:
    """The judges of a step under the caller's explicit choice: None when the caller's check owns them or they pass, the
    findings they report, or the refusal of a judge the mapping does not hold (the record is then never appended)."""
    if isinstance(owner, CheckOwnsJudges):
        return None
    if not isinstance(owner, RunDeclaredJudges):
        raise TypeError(
            "WHAT: RecordPorts.judges is neither RunDeclaredJudges nor CheckOwnsJudges. WHY: the record cannot tell who "
            "runs the judges of the step, and a record that skipped them would be accepted. HOW: pass "
            "RunDeclaredJudges(mapping) or CheckOwnsJudges() explicitly."
        )
    missing = tuple(
        check.judge
        for check in mode.checks_of(step.id)
        if check.judge not in owner.judges
    )
    if missing:
        return Rejected(JudgesNotVerified(step.id, missing))
    return run_judges(mode, step, admitted, owner.judges) or None
