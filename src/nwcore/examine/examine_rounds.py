"""The examine repair-round rule: when a new examination is refused, and what one examination counts as.

Total functions over immutable values. The granted count is the level's examinations, capped at the repair bound of
ADR-CORE-004 A28 (two repair iterations); the smaller of the two applies. Each owner decision admits one examination
beyond the grant. An examination admitted by an owner decision that ends rejected closes escalated. Reading and writing
the record is the file layer's job, not this module's.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.examine.examine_rounds_record import ExamineRoundsRecord
from nwcore.examine.levels import examine_level_named
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.domain.rigor.examine_limit import ExamineLimit


REPAIR_BOUND = 2


def granted(examine: ExamineLimit, level: str | None) -> int:
    """The examinations the level grants, with the repair rounds capped at the repair bound (the smaller applies)."""
    name = level or examine.default
    repairs = min(examine_level_named(examine, name).repair_rounds, REPAIR_BOUND)
    return 1 + repairs


def refusal_of(
    record: ExamineRoundsRecord | None,
    examine: ExamineLimit,
    level: str | None,
    *,
    longer_level_command: str,
) -> Defect | None:
    """Refuse a new examination once the granted examinations are used up and the last one did not pass.

    No record admits the first examination. An owner decision recorded on the scope admits one examination beyond the
    grant each. ``level`` names the level in effect; None takes the catalog default. A name the catalog does not hold
    is a programming error and raises.
    """
    if record is None:
        return None
    name = level or examine.default
    allowed = granted(examine, name)
    if record.last == "accepted" or record.examinations < allowed + len(
        record.owner_decisions
    ):
        return None
    grants = f"{allowed} examination" + ("" if allowed == 1 else "s")
    used = "it is" if allowed == 1 else "they are"
    return Defect(
        "ExamineRoundsExhausted: level " + name,
        f"level {name} grants {grants} and {used} used up; the cycle does not converge.",
        "Give each open problem to its owner; for another round choose a longer level "
        f"with {longer_level_command} {examine.longest_name()}, then examine again.",
    )


def accept_refusal(
    record: ExamineRoundsRecord | None, examine: ExamineLimit, level: str | None
) -> Defect | None:
    """Refuse an owner's acceptance by waiver unless the examinations are used up and the last one is indeterminate.

    A waiver counts in the next examination; at the last allowed examination there is none, so the owner
    accepts the examination itself. Accepting counts no examination: the record is read, never written.
    """
    name = level or examine.default
    allowed = granted(examine, name)
    if (
        record is not None
        and record.examinations >= allowed
        and record.last == "indeterminate"
    ):
        return None
    if record is None:
        state = "no examination is published yet"
    elif record.examinations < allowed:
        left = allowed - record.examinations
        state = (
            f"{record.examinations} of {allowed} examinations are used, so {left} "
            f"{'is' if left == 1 else 'are'} left"
        )
    else:
        state = f"the last examination ended {record.last}, not indeterminate"
    return Defect(
        "WaiverNotAdmitted: level " + name,
        f"an owner's waiver accepts an examination only at the last allowed one, when it ended indeterminate; {state}.",
        "Examine again while examinations are left; at the last allowed examination, waive its observation gaps "
        "and close the expectations with --revise.",
    )


def counted(
    record: ExamineRoundsRecord | None,
    outcome: str,
    iteration: dict | None = None,
) -> ExamineRoundsRecord:
    """The record after one more published examination with this outcome; a missing record counts from zero.

    ``iteration`` is the examination's history entry (its candidate, re-walk and kept counts); it is kept when given.
    """
    count = 0 if record is None else record.examinations
    iterations = () if record is None else record.iterations
    owners = () if record is None else record.owner_decisions
    if iteration is not None:
        iterations = (*iterations, dict(iteration))
    return ExamineRoundsRecord(
        examinations=count + 1,
        last=outcome,
        iterations=iterations,
        owner_decisions=owners,
    )


def with_owner_decision(
    record: ExamineRoundsRecord | None, text: str
) -> ExamineRoundsRecord:
    """The record with one owner decision appended: it admits one examination beyond the grant."""
    base = record or ExamineRoundsRecord(examinations=0, last="indeterminate")
    return ExamineRoundsRecord(
        examinations=base.examinations,
        last=base.last,
        iterations=base.iterations,
        owner_decisions=(*base.owner_decisions, text),
    )


def escalates(
    record: ExamineRoundsRecord | None,
    examine: ExamineLimit,
    level: str | None,
    outcome: str,
) -> bool:
    """Whether the examination being counted now is one an owner decision admitted and it ended rejected (A28).

    The examination counted now is number ``examinations + 1``; it is beyond the grant exactly when the record's count
    has already reached the grant.
    """
    if outcome != "rejected" or not record or not record.owner_decisions:
        return False
    return record.examinations >= granted(examine, level or examine.default)
