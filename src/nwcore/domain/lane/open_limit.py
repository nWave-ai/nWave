"""The open limit of lanes: the pure decision whether one more lane may open, and the count of the lanes already open.

The count is over facts the adapter read from the repository: each worktree of the project (its folder relative to the main
checkout, the branch it holds, whether it is locked or prunable, and whether its branch holds commits the trunk does not)
and each local branch (whether it holds commits the trunk does not). Owner decision D2: every linked worktree besides the
main checkout counts, and a local branch counts when no worktree holds it and it is not the trunk. Remote-tracking
references and tags never count. A lane open is allowed while the counted lanes are fewer than the limit; at the limit
it needs the human's words, which are kept in the decision and printed by the tool that opened the lane.

Pure: no file, process, clock, environment or tool is read here. Every argument is checked by its exact type on entry, so
a value of the wrong type is an argument refusal and nothing else runs.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.checks import exact, exact_text, items_of, refused_by_value
from nwcore.domain.lane.branch_fact import BranchFact
from nwcore.domain.lane.counted_kind import CountedKind
from nwcore.domain.lane.counted_lane import CountedLane
from nwcore.domain.lane.holds import Holds
from nwcore.domain.lane.human_words import HumanWords
from nwcore.domain.lane.open_permit import OpenPermit
from nwcore.domain.lane.worktree_fact import WorktreeFact
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


WORDS_OPTION = "--authorized-by TEXT"


@dataclass(frozen=True)
class OpenLimit:
    """The most lanes that may be open at once: a whole number of at least 1. The configuration check refuses any other
    value with what, why and how before it reaches the domain, so an OpenLimit of another value cannot be built: the
    constructor raises, because building one is a programming error."""

    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value < 1:
            raise ValueError(
                "WHAT: an OpenLimit holds a whole number of at least 1. WHY: the limit gates every open. "
                "HOW: take the value from the configuration check, which refuses any other value."
            )


@refused_by_value
def count_open_lanes(worktrees: tuple, branches: tuple, trunk: str):
    """The lanes counted from the worktree facts and the branch facts, besides the trunk branch name. The main checkout never
    counts; every other worktree counts as itself, a trunk branch included; a branch counts only when no worktree holds it."""
    items_of(
        worktrees,
        tuple,
        "count_open_lanes",
        "worktrees",
        "a WorktreeFact",
        lambda item: type(item) is WorktreeFact,
    )
    items_of(
        branches,
        tuple,
        "count_open_lanes",
        "branches",
        "a BranchFact",
        lambda item: type(item) is BranchFact,
    )
    name = exact_text(trunk, "count_open_lanes", "trunk")
    if sum(1 for worktree in worktrees if worktree.main) != 1:
        return refuse(
            "LaneListingUnreadable: the main checkout",
            "the listing does not name exactly one main checkout, so the open limit cannot tell which worktrees count",
            "list the worktrees of the repository again; nothing was opened",
        )
    held = frozenset(
        worktree.branch for worktree in worktrees if worktree.branch is not None
    )
    counted = [
        CountedLane(_kind(worktree), _name(worktree), _holds(worktree))
        for worktree in worktrees
        if not worktree.main
    ]
    counted.extend(
        CountedLane(
            CountedKind.BRANCH, branch.name, Holds.YES if branch.holds else Holds.NO
        )
        for branch in branches
        if branch.name != name and branch.name not in held
    )
    return Built(tuple(counted))


@refused_by_value
def decide_open(limit: OpenLimit, counted: tuple, words: HumanWords):
    """The decision of one lane open: a permit when fewer lanes are counted than the limit, or when the human's words are not
    blank; otherwise a refusal that carries what, why and how. Blank words at the limit are a missing fact, not an
    authorization. Total: every argument is checked by its exact type before any use."""
    checked_limit = exact(limit, OpenLimit, "decide_open", "limit")
    value = checked_limit.value
    items_of(
        counted,
        tuple,
        "decide_open",
        "counted",
        "a CountedLane",
        lambda item: type(item) is CountedLane,
    )
    given = exact(words, HumanWords, "decide_open", "words")
    text = (
        None if given.text is None else exact_text(given.text, "decide_open", "words")
    )
    if len(counted) < value:
        return Built(OpenPermit(authorized=False, words=None))
    if text is None:
        return _held(counted, value)
    if text.strip() == "":
        return refuse(*_blank_words())
    return Built(OpenPermit(authorized=True, words=text))


def _kind(worktree: WorktreeFact) -> CountedKind:
    if worktree.prunable:
        return CountedKind.PRUNABLE
    if worktree.locked:
        return CountedKind.LOCKED
    if worktree.branch is None:
        return CountedKind.DETACHED
    return CountedKind.ON_BRANCH


def _name(worktree: WorktreeFact) -> str:
    return worktree.label if worktree.branch is None else worktree.branch


def _holds(worktree: WorktreeFact) -> Holds:
    if worktree.holds is None:
        return Holds.UNDETERMINED
    return Holds.YES if worktree.holds else Holds.NO


_CONTROL_ESCAPES = {"\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _shown(name: str) -> str:
    """The name as one printed line: a backslash is doubled, a newline, carriage return or tab is written as \\n, \\r or \\t,
    and any other control character as \\xNN. The form is reversible, so no name can print as more than one line."""
    out = []
    for character in name:
        if character in _CONTROL_ESCAPES:
            out.append(_CONTROL_ESCAPES[character])
        elif ord(character) < 0x20 or ord(character) == 0x7F:
            out.append(f"\\x{ord(character):02x}")
        else:
            out.append(character)
    return "".join(out)


def _held(counted: tuple[CountedLane, ...], limit: int) -> Refused:
    lines = "\n".join(
        f"  {lane.kind.value} {_shown(lane.name)}: holds commits the trunk does not: {lane.holds.value}"
        for lane in counted
    )
    return refuse(
        f"OpenLimitReached: {len(counted)} counted lanes reach the limit {limit}",
        "finish the open work before adding more: each counted lane is work to integrate, to discard or to save with an archive tag, and old lanes rot or merge late",
        "integrate a finished lane; discard a lane; or save a lane under an archive tag named archive/NAME on its branch, then remove it; "
        f"or repeat the open with the human's words: {WORDS_OPTION}\n"
        "counted lanes:\n" + lines,
    )


def _blank_words() -> tuple[str, str, str]:
    return (
        f"MissingFact: {WORDS_OPTION} has no words",
        "the open is at the limit and only the human's words authorize one more lane; blank words do not",
        f"repeat the open with the human's words written in {WORDS_OPTION}, in plain text",
    )
