"""The review wording of this tool: the refusals a review verb gives, the remedy each one points at, and the verdict a
reviewer's named candidate becomes. The review log and its events are nwcore's; this module decides nothing about them.

Pure decisions over values. Every decision returns its outcome: the event to append, or `Refused` with what and why and
the remedy the shell turns into a command line. Nothing here reads a file, a clock or a process.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from nwcore.identity.identity import IDENTITY_SHAPE, parse_identity
from nwcore.result.outcome import Built
from nwcore.review.review_verdict import Verdict
from nwcore.review.verdict_defect import VerdictDefect


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.identity.identity import Identity
    from nwcore.review.review_log import ReviewLog
    from nwcore.review.verdict_admission import VerdictRefused

OUTCOMES = ("accepted", "rejected")
MIN_NAME_CHARS = 3


class Remedy(Enum):
    """The command a refusal points at; the shell writes the line."""

    PACKET = "packet"
    STATUS = "status"
    VERDICT = "verdict"
    SIZE = "size"


@dataclass(frozen=True)
class Refused:
    what: str
    why: str
    remedy: Remedy


@dataclass(frozen=True)
class VerdictDraft:
    """A verdict as its reviewer gave it, already well formed; its outcome is the one the answers derive."""

    reviewer: str
    candidate: Identity
    outcome: str = ""


def verdict_draft(reviewer: str, named: str) -> VerdictDraft | Refused:
    parsed = parse_identity(named)
    identity = parsed.value if isinstance(parsed, Built) else None
    problems = [*_short("--reviewer", reviewer, MIN_NAME_CHARS)]
    if identity is None:
        problems.append(
            f"--candidate '{named}' is not a candidate identity ({IDENTITY_SHAPE})"
        )
    if problems or identity is None:
        return Refused(
            what="; ".join(problems),
            why="a verdict says who gave it and which candidate identity it judged",
            remedy=Remedy.PACKET,
        )
    return VerdictDraft(reviewer.strip(), identity)


def verdict_event(
    log: ReviewLog, journal: Journal, draft: VerdictDraft, recorded_at: str
) -> Verdict:
    """The verdict nwcore admitted, as the event the log keeps."""
    return Verdict(
        seq=log.next_seq,
        recorded_at=recorded_at,
        reviewer=draft.reviewer,
        outcome=draft.outcome,
        candidate=draft.candidate.text,
        journal_records=len(journal.records),
    )


def verdict_refusal(refusal: VerdictRefused, frozen_text: str | None) -> Refused:
    """The wording of a verdict nwcore refused: the defect kind and the identities it returned.

    frozen_text is the candidate text the latest packet stored, read from the log: a stored text that is not an identity
    is kept out of the typed core, and its wording stays as it always was.
    """
    named = refusal.named.text
    current = refusal.current.text
    if refusal.defect is VerdictDefect.NO_PACKET:
        return Refused(
            what=f"no packet froze {named}",
            why="a verdict is given on the candidate a packet named for the reviewer; without the packet nothing says which candidate was judged",
            remedy=Remedy.PACKET,
        )
    if refusal.defect is VerdictDefect.CANDIDATE_CHANGED:
        frozen_note = (
            ""
            if frozen_text is None or frozen_text in (named, current)
            else f" (frozen last: {frozen_text})"
        )
        return Refused(
            what=f"the verdict names {named}, but the candidate is now {current}{frozen_note}",
            why="a verdict holds only for the identity it judged; a changed candidate needs a new verdict, and the old one cannot be applied to it",
            remedy=Remedy.PACKET,
        )
    return Refused(
        what=f"a verdict is already recorded for {named}",
        why="the verdict policy keeps one verdict per candidate, so a second verdict for it is refused",
        remedy=Remedy.VERDICT,
    )


def _short(option: str, value: str, minimum: int) -> list[str]:
    length = len(value.strip())
    if length >= minimum:
        return []
    return [f"{option} needs at least {minimum} characters, got {length}"]
