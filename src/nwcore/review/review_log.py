"""The review log of a workspace: the events a review kept, in the order they were recorded, and the selections over them.

Pure values: the log, the journal and the identity are arguments. The stored line of each event is nwcore's
review_event_codec; the refusals of a verb are the tool's own wording.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.review.answer_record import Answer
from nwcore.review.carried_review import Carried
from nwcore.review.floor_finding import FloorFinding
from nwcore.review.review_note import ReviewNote
from nwcore.review.review_observation import ReviewObservation
from nwcore.review.review_packet import Packet
from nwcore.review.review_verdict import Verdict


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.identity.identity import Identity


Event = (
    Packet | Verdict | Answer | ReviewNote | ReviewObservation | FloorFinding | Carried
)


@dataclass(frozen=True)
class ReviewLog:
    events: tuple[Event, ...] = ()

    @property
    def packets(self) -> tuple[Packet, ...]:
        return tuple(event for event in self.events if isinstance(event, Packet))

    @property
    def verdicts(self) -> tuple[Verdict, ...]:
        return tuple(event for event in self.events if isinstance(event, Verdict))

    @property
    def latest_packet(self) -> Packet | None:
        return self.packets[-1] if self.packets else None

    @property
    def latest_verdict(self) -> Verdict | None:
        return self.verdicts[-1] if self.verdicts else None

    @property
    def next_seq(self) -> int:
        return len(self.events) + 1

    def answers_for(self, subject: str) -> dict[str, Answer]:
        """The latest answer to each question for this candidate; a later answer to the same question replaces it."""
        latest: dict[str, Answer] = {}
        for event in self.events:
            if isinstance(event, Answer) and event.subject == subject:
                latest[event.question] = event
        return latest

    def findings_for(self, subject: str) -> tuple[FloorFinding, ...]:
        """The danger-floor findings recorded for this candidate, in the order they were recorded."""
        return tuple(
            event
            for event in self.events
            if isinstance(event, FloorFinding) and event.subject == subject
        )

    def notes_for(self, subject: str) -> tuple[ReviewNote, ...]:
        """The notes recorded for this candidate, in the order they were recorded."""
        return tuple(
            event
            for event in self.events
            if isinstance(event, ReviewNote) and event.subject == subject
        )

    @property
    def carries(self) -> tuple[Carried, ...]:
        return tuple(event for event in self.events if isinstance(event, Carried))

    @property
    def observations(self) -> tuple[ReviewObservation, ...]:
        return tuple(
            event for event in self.events if isinstance(event, ReviewObservation)
        )


def packet_event(
    log: ReviewLog,
    journal: Journal,
    identity: Identity,
    recorded_at: str,
    decision: str = "",
) -> Packet:
    """The packet nwcore admitted, as the event the log keeps."""
    return Packet(
        seq=log.next_seq,
        recorded_at=recorded_at,
        candidate=identity.text,
        journal_records=len(journal.records),
        decision=decision,
    )


def verdict_for(log: ReviewLog, identity: str) -> Verdict | None:
    """The latest verdict that holds for this identity; a verdict for any other identity is not it."""
    return next(
        (
            verdict
            for verdict in reversed(log.verdicts)
            if verdict.candidate == identity
        ),
        None,
    )
