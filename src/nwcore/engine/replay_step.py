"""The replay of the stale steps of a journal: the batch that records again each replayable stale step, in schema order,
from the submission its latest record kept.

replay takes the journal lock and runs the batch; replay_in runs the batch inside a lock its caller holds, which is how a
replayable record runs its follow-up after its own append, under the same lock. Each step is recorded again by the
record engine. A step the batch refuses stops it: the records it appended before the refusal stay, and the refusal is
returned as the ReplayRefused payload, naming the step. A batch that is still stale after its bound returns the
ReplayDoesNotSettle payload.

An error raised while a replayed step is recorded is handed to the translator, which returns the error to raise. The
translator is the caller's: the engine states no wording. Without a translator every error is raised as it is. The
selection of the stale steps is outside the translator: its errors are raised as they are.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from nwcore.admission import Submission
from nwcore.domain.journal.journal_unreadable import JournalUnreadable
from nwcore.engine.record_step import record_in
from nwcore.engine.rejected import Rejected
from nwcore.engine.replay_does_not_settle import ReplayDoesNotSettle
from nwcore.engine.replay_refused import ReplayRefused
from nwcore.handoff.handoff_view import HandoffView
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.journal.record import Record
    from nwcore.engine.record_ports import RecordPorts
    from nwcore.engine.record_view import RecordView
    from nwcore.engine.recorded import Recorded
    from nwcore.mode import Mode
    from nwcore.ports.journal.journal_session_port import JournalSessionPort


Translate = Callable[[Exception, str, Submission], Exception]


def replay(
    mode: Mode,
    view: RecordView,
    ports: RecordPorts,
    *,
    translate: Translate | None = None,
) -> Built[tuple[Recorded, ...]] | Rejected:
    """Record again the stale steps under the journal lock, as one batch with no record it follows."""
    with ports.journal.exclusive() as session:
        outcome = replay_in(session, mode, view, ports, after=None, translate=translate)
    if isinstance(outcome, Rejected):
        return outcome
    return Built(outcome)


def replay_in(  # noqa: PLR0913 - the batch reads the mode, the view, the ports and the record it follows, inside the lock
    session: JournalSessionPort,
    mode: Mode,
    view: RecordView,
    ports: RecordPorts,
    *,
    after: Record | None,
    translate: Translate | None = None,
) -> tuple[Recorded, ...] | Rejected:
    """Record again the stale steps inside a lock the caller holds, in schema order, until none is stale. The stale set
    is read again before each step, from the journal and the reopened names the view declares at that moment."""
    replayed: list[Recorded] = []
    for _ in range(len(mode.steps) ** 2):
        try:
            journal = session.snapshot()
        except JournalUnreadable as refusal:
            return Rejected(refusal)
        log = view.review()
        stale = HandoffView.fold(
            mode, view.size, journal.records, view.reopened(journal, log)
        ).replayable()
        if not stale:
            return tuple(replayed)
        step_id = stale[0]
        latest = next(
            record for record in reversed(journal.records) if record.step == step_id
        )
        submission = Submission.from_given(latest.given)
        try:
            result = record_in(session, mode, view, step_id, submission, ports)
        except Exception as error:
            translated = (
                error if translate is None else translate(error, step_id, submission)
            )
            if translated is error:
                raise
            raise translated from None
        if isinstance(result, Rejected):
            return Rejected(ReplayRefused(after, step_id, submission, result.payload))
        replayed.append(result.value)
    return Rejected(ReplayDoesNotSettle())


def stale_what(
    step_id: str,
    what: str,
    after: Record | None,
    *,
    kept: Callable[[Record], str],
    stale: Callable[[str, str], str],
) -> str:
    """The WHAT of a stale refusal: the stale sentence for the step, after the kept sentence of the record that triggered
    the replay when there is one. The caller words both sentences; the engine decides only where they go."""
    if after is None:
        return stale(step_id, what)
    return f"{kept(after)}; {stale(step_id, what)}"
