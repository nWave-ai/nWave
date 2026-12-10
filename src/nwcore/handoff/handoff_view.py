"""The handoff view: due, next, remaining, stale and replayable, folded in memory from the journal records.

The fold keeps, per recorded step, the count of records of each step it relies on at the step's last write (the order
witness), and the count of records of every step. Staleness compares those counts with the counts now. A size decides
only which steps are due; it never changes which steps are recorded, so a step recorded at one size stays recorded at
every size. Nothing is stored: a view is folded again from the records whenever it is needed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nwcore.handoff.awaiting import Awaiting
from nwcore.handoff.blocked import Blocked
from nwcore.handoff.complete import Complete
from nwcore.handoff.edge import Edge
from nwcore.handoff.edge_of import classify_edge
from nwcore.handoff.order_witness import OrderWitness
from nwcore.handoff.pause import Pause
from nwcore.handoff.ready import Ready
from nwcore.handoff.sequenced_step import SequencedStep
from nwcore.handoff.step_status import StepStatus
from nwcore.handoff.upstream_closure import upstream_closure


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from nwcore.domain.sizes.size import Size
    from nwcore.handoff.next_state import NextState
    from nwcore.handoff.pause_answer import PauseAnswer
    from nwcore.handoff.recorded_step import RecordedStep
    from nwcore.mode.mode import Mode


@dataclass(frozen=True)
class HandoffView:
    mode: Mode
    size: Size | None
    counts: Mapping[str, int]
    witnesses: Mapping[str, Mapping[str, OrderWitness]]
    reopened: frozenset[str]
    last: RecordedStep | None = field(
        default=None, compare=False, hash=False, repr=False
    )

    @classmethod
    def fold(
        cls,
        mode: Mode,
        size: Size | None,
        records: Iterable[RecordedStep],
        reopened: frozenset[str] = frozenset(),
    ) -> HandoffView:
        """Folds the records in order. A record of a step the mode does not declare is ignored, as the legacy progress
        ignores it. A record of a declared step takes the witnesses of its whole raw upstream closure at the moment it is
        written, zero for a step with no record yet."""
        declared = frozenset(mode.ids)
        counts: dict[str, int] = {}
        witnesses: dict[str, dict[str, OrderWitness]] = {}
        last: RecordedStep | None = None
        for record in records:
            last = record
            name = record.step
            if name not in declared:
                continue
            witnesses[name] = {
                upstream: OrderWitness(counts.get(upstream, 0))
                for upstream in upstream_closure(mode, name)
            }
            counts[name] = counts.get(name, 0) + 1
        return cls(mode, size, counts, witnesses, frozenset(reopened), last)

    def due(self) -> tuple[str, ...]:
        return self.mode.due_ids(self.size)

    def next(self) -> str | None:
        return self.mode.next_due(frozenset(self.counts), self.size)

    def remaining(self) -> tuple[str, ...]:
        return tuple(step_id for step_id in self.due() if step_id not in self.counts)

    def stale(self) -> tuple[str, ...]:
        """The recorded steps whose upstream has a record made after their own last write, or that a reopened name
        touches: the step itself, or a step it relies on. Stale is not claimed for a step with no record."""
        return tuple(step.id for step in self.mode.steps if self._is_stale(step.id))

    def replayable(self) -> tuple[str, ...]:
        """The stale steps a replay may record again: never a stale verdict step, and never a step relying on one."""
        stale = self.stale()
        held = frozenset(step_id for step_id in stale if self._is_verdict(step_id))
        return tuple(
            step_id
            for step_id in stale
            if step_id not in held and not held & upstream_closure(self.mode, step_id)
        )

    def _is_stale(self, step_id: str) -> bool:
        if step_id not in self.counts:
            return False
        upstream = upstream_closure(self.mode, step_id)
        if self.reopened & (upstream | {step_id}):
            return True
        witnesses = self.witnesses[step_id]
        return any(
            classify_edge(witnesses.get(name), self.counts.get(name, 0)) is Edge.STALE
            for name in upstream
        )

    def _is_verdict(self, step_id: str) -> bool:
        step = self.mode.find(step_id)
        return step is not None and step.verdict

    def unmet(self, step_id: str) -> tuple[str, ...]:
        """The needs of a step still missing, reached through the steps the size skips. A name the mode does not declare
        has no needs, so nothing is missing for it."""
        if self.mode.find(step_id) is None:
            return ()
        return tuple(
            need
            for need in self.mode.effective_needs(step_id, self.size)
            if need not in self.counts
        )

    def statuses(self) -> tuple[StepStatus, ...]:
        """One status per due step, in declared order: its revisions, the needs still missing, and its label."""
        return tuple(
            StepStatus(step_id, self.counts.get(step_id, 0), self.unmet(step_id))
            for step_id in self.due()
        )

    def pending_pause(
        self, answers: Iterable[PauseAnswer], interactive: bool
    ) -> Pause | None:
        """The question the person must answer now: in interactive mode, when the last record is a pause of the declared
        size and no answer names that record. The answers are an input; nothing is read from a store."""
        last = self.last
        if not interactive or last is None:
            return None
        if not self.mode.pauses_after(last.step, self.size):
            return None
        if not isinstance(last, SequencedStep):
            raise ValueError(
                f"WHAT: the last record of step '{last.step}' carries no sequence number, so the pause after it cannot name "
                "the record it follows. WHY: a pause question names the record by its sequence number, and a record folded "
                "without one has none. HOW: fold the records the store wrote, which carry seq, for example the Record values "
                "of nwcore.domain.journal.record."
            )
        if any(answer.after_seq == last.seq for answer in answers):
            return None
        return Pause.after(last.seq, last.step, self.next())

    def next_state(
        self, answers: Iterable[PauseAnswer], interactive: bool
    ) -> NextState:
        """The next state of the run, classified in the order the shell checks it: an unanswered pause first, then the
        ready step, then complete, and otherwise blocked on the first remaining step and the needs it still misses."""
        pause = self.pending_pause(answers, interactive)
        if pause is not None:
            return Awaiting(pause)
        step_id = self.next()
        if step_id is not None:
            return Ready(step_id)
        remaining = self.remaining()
        if not remaining:
            return Complete()
        return Blocked(remaining[0], self.unmet(remaining[0]))
