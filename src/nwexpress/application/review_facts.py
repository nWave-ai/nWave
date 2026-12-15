"""The facts nwcore's review decisions read, derived from the review log on each call.
This module is the temporary adapter of the review move (owner rule O9): the log, the folds over it
and the events they hold stay in nwexpress. The decisions in nwcore read only the values built here, and the wording
of every refusal stays in the wrapper.

Legacy text semantics: the log is read as it always was, so a stored candidate text that is not an identity, or a
stored verdict outcome that is not accepted or rejected, is kept out of the typed facts. Such a text equals no candidate
that a packet or a verdict can name, so every comparison the old code made gives the same answer without it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.identity.identity import parse_identity
from nwcore.result.outcome import Built
from nwcore.review.held_verdict import HeldVerdict
from nwcore.review.outcome import Outcome
from nwcore.review.review_facts import ReviewFacts
from nwcore.review.review_log import verdict_for
from nwcore.review.reviewer import Reviewer


if TYPE_CHECKING:
    from nwcore.identity.identity import Identity
    from nwcore.review.review_log import ReviewLog
    from nwcore.review.review_verdict import Verdict


OUTCOME_VALUES = {outcome.value for outcome in Outcome}


def identity_or_none(text: str) -> Identity | None:
    """The identity this stored text names exactly, or None when the text is not the text of an identity."""
    parsed = parse_identity(text)
    if isinstance(parsed, Built) and parsed.value.text == text:
        return parsed.value
    return None


def _held(verdict: Verdict) -> HeldVerdict | None:
    candidate = identity_or_none(verdict.candidate)
    if candidate is None or verdict.outcome not in OUTCOME_VALUES:
        return None
    return HeldVerdict(
        candidate=candidate,
        outcome=Outcome(verdict.outcome),
        reviewer=Reviewer(verdict.reviewer),
    )


def review_facts(log: ReviewLog, current: Identity) -> ReviewFacts:
    latest_packet = log.latest_packet
    latest_verdict = log.latest_verdict
    held = verdict_for(log, current.text)
    return ReviewFacts(
        current=current,
        frozen=None
        if latest_packet is None
        else identity_or_none(latest_packet.candidate),
        frozen_ever=frozenset(
            identity
            for identity in (
                identity_or_none(packet.candidate) for packet in log.packets
            )
            if identity is not None
        ),
        verdicted=frozenset(
            identity
            for identity in (
                identity_or_none(verdict.candidate) for verdict in log.verdicts
            )
            if identity is not None
        ),
        held=None if held is None else _held(held),
        latest_verdict=None if latest_verdict is None else _held(latest_verdict),
        open_finding_ids=(),
    )
