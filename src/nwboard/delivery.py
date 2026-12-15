"""The delivery facts of a card, decided from values only.

A delivery is a run record nwexpress writes in its lane: journal.jsonl and review.jsonl in the lane's private folder, REQUEST.md in the feature folder. Its first line
may link cards ("Card: t-NNNN", or "Card: t-NNNN, t-MMMM" for several). This module decides which card a delivery
links, the status and note each linked card should have, and the change the board should make. It reads no file,
no clock and no process: the readers in nwboard_workspaces.py and the store in nwboard.py do that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final


if TYPE_CHECKING:
    from collections.abc import Mapping

TODO_ID: Final = re.compile(r"^t-\d{4,}$")
CARD_PREFIX: Final = "Card: "
CANDIDATE_COMMIT: Final = "commit:"
ACCEPTED: Final = "accepted"
DOING: Final = "doing"
INTEGRATED: Final = "integrated"
# A card in one of these statuses is never changed by the derivation: blocked and done are set by hand, and
# integrated never moves back.
HELD_STATUSES: Final = frozenset({"blocked", "done", INTEGRATED})
AUTO_PREFIX: Final = "auto: "
NOTE_SEPARATOR: Final = " || "


# ── Link: the first line of REQUEST.md ─────────────────────────────────────


@dataclass(frozen=True)
class Link:
    ids: tuple[str, ...]


@dataclass(frozen=True)
class Absent:
    """The first line is not a card line at all."""


@dataclass(frozen=True)
class Malformed:
    line: str


@dataclass(frozen=True)
class Misplaced:
    """A Card line on a later line of REQUEST.md: the board reads the link from the first line only."""

    number: int
    line: str


CardLine = Link | Absent | Malformed | Misplaced


def parse_card_line(first_line: str) -> CardLine:
    """Exactly 'Card: ' then one or more card ids separated by ', '; any other 'card:' spelling is malformed."""
    line = first_line.rstrip()
    if line.startswith(CARD_PREFIX):
        ids = tuple(line[len(CARD_PREFIX) :].split(", "))
        if all(TODO_ID.match(card_id) for card_id in ids):
            return Link(ids)
        return Malformed(line)
    if line[:5].casefold() == "card:":
        return Malformed(line)
    return Absent()


def card_line_of(lines: tuple[str, ...]) -> CardLine:
    """The link of a request: its first line, or else the first later line that starts with 'Card:'."""
    if not lines:
        return Absent()
    first = parse_card_line(lines[0])
    if not isinstance(first, Absent):
        return first
    for number, line in enumerate(lines[1:], start=2):
        if line.startswith("Card:"):
            return Misplaced(number, line.rstrip())
    return Absent()


# ── Facts of one delivery, read from its records ───────────────────────────


@dataclass(frozen=True)
class Packet:
    seq: int
    journal_records: int
    candidate: str


@dataclass(frozen=True)
class Verdict:
    seq: int
    journal_records: int
    outcome: str
    candidate: str


@dataclass(frozen=True)
class Problem:
    where: str
    what: str
    why: str
    how: str


@dataclass(frozen=True)
class Delivery:
    """A readable delivery. steps is the journal's step names in order.

    root is the git repository the delivery's commits are in when it is not a clone folder: a linked worktree
    records its toplevel in baseline.json, and None when no such record exists."""

    where: str
    name: str
    card: CardLine
    green_step: str | None
    steps: tuple[str, ...]
    packets: tuple[Packet, ...]
    verdicts: tuple[Verdict, ...]
    root: str | None = None
    floors: tuple[str, ...] = ()
    current: bool | None = None

    @property
    def has_records(self) -> bool:
        return bool(self.steps or self.packets or self.verdicts)


@dataclass(frozen=True)
class Unreadable:
    """A delivery whose records could not be read: its problem is reported and the cards it claims do not move."""

    where: str
    name: str
    claims: tuple[str, ...]
    problem: Problem


DeliveryRead = Delivery | Unreadable


# ── The board's view of a card, the trunk, and the decision ────────────────


@dataclass(frozen=True)
class CardState:
    id: str
    status: str
    note: str | None
    delivery: str | None
    settled: bool = False


@dataclass(frozen=True)
class TrunkCheck:
    head: str
    on_trunk: bool


@dataclass(frozen=True)
class Keep:
    """No record yet: the card keeps its status."""


@dataclass(frozen=True)
class Move:
    status: str
    note: str


Derived = Keep | Move


@dataclass(frozen=True)
class Change:
    card: str
    status: str
    note: str
    delivery: str


@dataclass(frozen=True)
class Decision:
    changes: tuple[Change, ...]
    problems: tuple[Problem, ...]
    unlinked: int
    missing: int


# ── Derivation ─────────────────────────────────────────────────────────────


def valid_verdict(delivery: Delivery) -> Verdict | None:
    """The latest verdict when it is for the latest frozen packet."""
    if not delivery.packets or not delivery.verdicts:
        return None
    packet = max(delivery.packets, key=lambda p: p.seq)
    verdict = max(delivery.verdicts, key=lambda v: v.seq)
    if verdict.seq < packet.seq or verdict.candidate != packet.candidate:
        return None
    return verdict


def candidate_to_check(delivery: Delivery) -> str | None:
    """The accepted candidate whose trunk status decides integration, or None when no check is needed."""
    verdict = valid_verdict(delivery)
    if verdict is None or verdict.outcome != ACCEPTED:
        return None
    if delivery.current is False or verdict.candidate in delivery.floors:
        return None
    return verdict.candidate


def derive(delivery: Delivery, trunk: TrunkCheck | None) -> Derived:
    """The status and note the delivery's records give its card, in this precedence."""
    verdict = valid_verdict(delivery)
    if verdict is not None and verdict.outcome == ACCEPTED:
        if verdict.candidate in delivery.floors:
            return Move(
                DOING,
                "a danger-floor finding is recorded on the accepted candidate; it is not integrated",
            )
        if delivery.current is False:
            return Move(
                DOING,
                "superseded: the current answers and danger-floor findings no longer derive an accepted review of the candidate",
            )
        if trunk is None:
            raise ValueError(
                "an accepted candidate needs its trunk check before it is derived"
            )
        if trunk.on_trunk:
            return Move(INTEGRATED, f"on trunk {trunk.head[:12]}")
        return Move(DOING, "accepted, waiting for integration")
    if verdict is not None:
        return Move(DOING, "rejected, rework")
    if delivery.packets:
        return Move(DOING, "in review")
    if delivery.steps:
        return Move(DOING, f"step reached: {delivery.steps[-1]}")
    return Keep()


def last_auto_note(note: str | None) -> str | None:
    automatic = [
        segment
        for segment in (note or "").split(NOTE_SEPARATOR)
        if segment.startswith(AUTO_PREFIX)
    ]
    return automatic[-1] if automatic else None


def plan_change(card: CardState, workspace: str, derived: Derived) -> Change | None:
    """The change the card needs, or None: a held card, no record, or a status and last note already derived."""
    if card.status in HELD_STATUSES or isinstance(derived, Keep):
        return None
    note = f"{AUTO_PREFIX}{derived.note}"
    if card.status == derived.status and last_auto_note(card.note) == note:
        return None
    return Change(card.id, derived.status, note, workspace)


# ── Problems, each with what, why and how ──────────────────────────────────


def malformed_problem(delivery: Delivery, line: str) -> Problem:
    return Problem(
        where=delivery.where,
        what=f"the first line of {delivery.where}/REQUEST.md is not a card line: {line!r}",
        why="the board links a delivery to a card only by the exact form 'Card: t-NNNN', with one or more ids separated by ', '; this line links nothing, so its card would never move",
        how="write the first line as 'Card: t-NNNN' with the id nwboard todo list shows for the card, or remove the line if the delivery tracks no card",
    )


def unknown_card_problem(delivery: Delivery, card_id: str) -> Problem:
    return Problem(
        where=delivery.where,
        what=f"{delivery.where}/REQUEST.md names card {card_id}, which is not on the board",
        why="a Card line links a delivery only to a card of the board; the records of the delivery cannot move a card that is not there",
        how="correct the id on the Card line of REQUEST.md to one listed by nwboard todo list",
    )


def unlinked_problem(delivery: Delivery) -> Problem:
    return Problem(
        where=delivery.where,
        what=f"{delivery.where} holds records of a delivery but its REQUEST.md has no Card line",
        why="the board cannot tell which card the delivery tracks, so no card follows its work",
        how=f"add the line 'Card: t-NNNN' as the first line of {delivery.where}/REQUEST.md, with the id of the card it delivers",
    )


def two_claims_problem(card_id: str, deliveries: tuple[Delivery, ...]) -> Problem:
    names = ", ".join(d.where for d in deliveries)
    return Problem(
        where=names,
        what=f"card {card_id} is claimed by {len(deliveries)} deliveries: {names}",
        why="one card follows one delivery; with two, the card would follow whichever was read last",
        how=f"keep the Card line for {card_id} in one request file and remove it from the others",
    )


def missing_problem(card: CardState, folder: str) -> Problem:
    return Problem(
        where=folder,
        what=f"card {card.id} claims the delivery folder {folder}, which no longer exists",
        why="a run record ends with its lane (ADR-CORE-003 Amendment 3, C2): a closed lane keeps no run record and nothing replays from the trunk, so the card keeps the status it had",
        how=f"when the delivery's commit is on the trunk the card settles by that commit; otherwise link a new delivery to card {card.id} with a Card line as the first line of its REQUEST.md",
    )


def damaged_problem(where: str, file_name: str, detail: str) -> Problem:
    return Problem(
        where=where,
        what=f"{where}/{file_name} is not a readable record: {detail}",
        why="a card follows its delivery only from records that can be read; a damaged record would move it on partial facts",
        how=f"repair or regenerate {file_name} with nwexpress, then read the board again",
    )


def trunk_problem(trunk: str, detail: str) -> Problem:
    return Problem(
        where=trunk,
        what=f"the trunk {trunk} is not a git repository that can be read: {detail}",
        why="a card is integrated only when its candidate is on the trunk, and no delivery card can be compared with a trunk that is not there",
        how="set NWBOARD_TRUNK to the git repository of the project, or run nwboard from the project checkout",
    )


def candidate_problem(where: str, candidate: str, detail: str) -> Problem:
    return Problem(
        where=where,
        what=f"the accepted candidate {candidate} of {where} cannot be compared with the trunk: {detail}",
        why="a card integrates only on a commit its own delivery clone holds and reaches, and every commit of that candidate is on the trunk; this one cannot be shown, so the card does not move",
        how="freeze a candidate the delivery's clone holds with nwexpress packet in that delivery, record its verdict again, then read the board again",
    )


def misplaced_problem(delivery: Delivery, card: Misplaced) -> Problem:
    return Problem(
        where=delivery.where,
        what=f"{delivery.where}/REQUEST.md has its Card line on line {card.number}, not on the first line",
        why="the board reads a card link only from the first line of REQUEST.md, so this link is ignored and its card does not follow the delivery",
        how=f"move the line {card.line!r} to the first line of {delivery.where}/REQUEST.md, above the request text, then read the board again",
    )


# ── The decision over every workspace at once ──────────────────────────────


def _claimed_ids(delivery: Delivery) -> tuple[str, ...]:
    return delivery.card.ids if isinstance(delivery.card, Link) else ()


def decide(
    cards: tuple[CardState, ...],
    reads: tuple[DeliveryRead, ...],
    checks: Mapping[str, TrunkCheck | Problem],
    trunk: Problem | None,
    runs: str,
) -> Decision:
    """The changes and problems of one read; a broken trunk, a damaged record or a failed check moves what it touches."""
    by_id = {card.id: card for card in cards}
    names = frozenset(read.name for read in reads)
    problems: list[Problem] = [] if trunk is None else [trunk]
    unlinked = 0
    claims: dict[str, list[Delivery]] = {}
    blocked: set[str] = set()
    for read in reads:
        if isinstance(read, Unreadable):
            problems.append(read.problem)
            blocked.update(read.claims)
            continue
        if isinstance(read.card, Malformed):
            problems.append(malformed_problem(read, read.card.line))
        if not read.has_records:
            continue
        if isinstance(read.card, Absent):
            unlinked += 1
            problems.append(unlinked_problem(read))
        if isinstance(read.card, Misplaced):
            unlinked += 1
            problems.append(misplaced_problem(read, read.card))
        for card_id in _claimed_ids(read):
            if card_id in by_id:
                claims.setdefault(card_id, []).append(read)
            else:
                problems.append(unknown_card_problem(read, card_id))
    changes = (
        [] if trunk is not None else _changes(by_id, claims, blocked, checks, problems)
    )
    missing = _missing(cards, set(claims) | blocked, names, runs, problems)
    return Decision(tuple(changes), tuple(problems), unlinked, missing)


def _changes(
    by_id: Mapping[str, CardState],
    claims: Mapping[str, list[Delivery]],
    blocked: set[str],
    checks: Mapping[str, TrunkCheck | Problem],
    problems: list[Problem],
) -> list[Change]:
    changes: list[Change] = []
    for card_id, deliveries in claims.items():
        if card_id in blocked:
            continue
        if len(deliveries) > 1:
            problems.append(two_claims_problem(card_id, tuple(deliveries)))
            continue
        delivery = deliveries[0]
        trunk_check: TrunkCheck | None = None
        if candidate_to_check(delivery) is not None:
            outcome = checks[delivery.name]
            if isinstance(outcome, Problem):
                problems.append(outcome)
                continue
            trunk_check = outcome
        change = plan_change(
            by_id[card_id], delivery.name, derive(delivery, trunk_check)
        )
        if change is not None:
            changes.append(change)
    return changes


def _missing(
    cards: tuple[CardState, ...],
    claimed: set[str],
    folders: frozenset[str],
    runs: str,
    problems: list[Problem],
) -> int:
    count = 0
    for card in cards:
        if (
            card.delivery is None
            or card.delivery in folders
            or card.id in claimed
            or card.settled
        ):
            continue
        count += 1
        problems.append(missing_problem(card, f"{runs}/{card.delivery}"))
    return count
