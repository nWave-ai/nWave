"""The outcome one examination derives from its answers, and whether it counts an examination round.

One pure rule, owned here (ADR-CORE-004 Amendment 4, A27 and A29). A row is met, not examined (with its reason), or unmet
with one class. Only a `must` row decides the outcome. A `should` row never does: its unmet answer is a card and its not
examined answer is residual risk, and the caller prints both.

- A must row unmet on any class but observation_gap rejects, and so does a floor finding (A29), which behaves as one.
- An unmet observation gap, or a must row not examined, leaves the examination indeterminate unless the owner's waiver
  answers it. A waiver answers a verdict only when `waivable` admits it: an observation gap, or a not_examined row whose
  reason is `unobservable`. The snapshot that copies a waiver into a verdict applies the same predicate, so a verdict
  that carries a waiver is always one the owner may waive.
- An indeterminate examination whose cause is a must row not examined that no waiver answers counts no round; every other
  examination counts.

The rule never stores its answer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


GAP_CLASS = "observation_gap"
UNOBSERVABLE_REASON = "unobservable"


def waivable(row: Mapping, reason: str | None) -> bool:
    """Whether the owner may waive a verdict: an unmet observation gap, or a not_examined row whose reason is unobservable."""
    if row["verdict"] == "unmet":
        return row.get("class") == GAP_CLASS
    return (
        row["verdict"] == "not_examined"
        and reason is not None
        and reason.strip() == UNOBSERVABLE_REASON
    )


def _unanswered(identity: str, row: Mapping, covered: frozenset[str]) -> bool:
    """A gap or a not examined row that no waiver copy answers; the owner's acceptance answers only a gap (at the last round)."""
    if "waiver" in row:
        return False
    if row["verdict"] == "not_examined":
        return True
    return row["verdict"] == "unmet" and identity not in covered


def examination_outcome(
    verdicts: Mapping[str, Mapping],
    accepted: Iterable[str] = (),
    should: Iterable[str] = (),
    floors: Iterable[str] = (),
) -> str:
    """accepted, rejected or indeterminate for the verdict rows, the owner's accepted identities, the should rows and the floor findings."""
    covered = frozenset(accepted)
    optional = frozenset(should)
    binding = tuple(
        (identity, row)
        for identity, row in verdicts.items()
        if identity not in optional
    )
    if tuple(floors) or any(
        row["verdict"] == "unmet" and row.get("class") != GAP_CLASS
        for _, row in binding
    ):
        return "rejected"
    if any(_unanswered(identity, row, covered) for identity, row in binding):
        return "indeterminate"
    return "accepted"


def counts_a_round(
    verdicts: Mapping[str, Mapping],
    accepted: Iterable[str] = (),
    should: Iterable[str] = (),
    floors: Iterable[str] = (),
) -> bool:
    """Whether the examination counts a round: every examination does except one indeterminate because a must row is not examined and unanswered."""
    if examination_outcome(verdicts, accepted, should, floors) != "indeterminate":
        return True
    covered = frozenset(accepted)
    optional = frozenset(should)
    return not any(
        row["verdict"] == "not_examined" and _unanswered(identity, row, covered)
        for identity, row in verdicts.items()
        if identity not in optional
    )
