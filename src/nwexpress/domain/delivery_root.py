"""Which root a delivery may write in, decided from values only.

The lane open command marks each worktree it makes with MARKER_KEY, whose value is the clone's own toplevel path. A root is
admitted when it carries that marker for its own toplevel, or when it is a git linked worktree: a worktree commits on
its own branch and leaves the primary checkout untouched. Once init has recorded an anchor, the root must also be the
one init ran in. Git reads and writes live in the infrastructure; this module decides.

The decision is the precondition table the flow pack holds for this root's scope, run by nwcore's runner over the facts of
the root. This module words the refusal of each row that does not hold; the first failing row is the refusal shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.application.flow.admit import admit
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.flow.precondition_table import PreconditionTable


MARKER_KEY = "nwexpress.delivery-clone"
NOT_A_DELIVERY_WORKTREE = "not-a-delivery-worktree"
NOT_THE_INIT_CLONE = "not-the-init-clone"


@dataclass(frozen=True)
class RootFacts:
    """root: the toplevel of the declared root. marked: the clone marker equals that toplevel. linked: the root is a git
    linked worktree rather than the primary working tree. anchor: the toplevel init recorded in the baseline, or None
    when no anchor is known. prefeature: the root is the workspace's own pre-feature copy (see prefeature_copy); the
    anchor clause does not apply to it, since the copy is a second legitimate root the workspace itself creates."""

    root: str
    marked: bool
    anchor: str | None
    linked: bool = False
    prefeature: bool = False


def _where(command: str) -> str:
    """The location flag each delivery command takes: init uses the current directory, prompt requires --repo-root."""
    if command == "init":
        return "from inside <new directory>"
    if command == "prompt":
        return "with --repo-root <new directory>"
    return "from inside <new directory> or with --repo-root <new directory>"


def _admission_facts(facts: RootFacts) -> dict[str, object]:
    """The named facts the table reads. The anchor the second row compares with is the root itself when no anchor applies."""
    anchor_in_effect = (
        facts.anchor
        if facts.anchor is not None and not facts.prefeature
        else facts.root
    )
    return {
        "delivery-worktree": facts.marked or facts.linked,
        "root": facts.root,
        "anchor-in-effect": anchor_in_effect,
    }


def _not_a_delivery_worktree_what(root: str) -> str:
    return f"the root {root} is neither a delivery worktree made by nwexpress lane open nor a git linked worktree, so it may be your primary checkout"


def _not_a_delivery_worktree(facts: RootFacts, command: str) -> Refusal:
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=_not_a_delivery_worktree_what(facts.root),
        why="a delivery edits and commits in its root, so the root must not be the primary checkout the user works in; a linked worktree commits on its own branch and leaves that checkout untouched, a worktree the lane open command made is known not to be it, and a separate clone without the marker may be it",
        how=f"from your checkout, run 'git worktree add <new directory> -b <branch>' and then run {command} {_where(command)}; or open the lane with 'nwexpress lane open --repo-root <your checkout> --feature <name> --base HEAD' and then run {command} {_where(command)}",
    )


def unreadable_root_refusal(root: str, how: str) -> Refusal:
    """The refusal of a root git does not read as a checkout: it cannot be shown to be a worktree the lane open command made
    or a linked worktree, so it is refused as the primary checkout may be. The caller states the remedy: the commands that
    open a lane in the checkout the user names, initialize its run and run the refused call there."""
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=_not_a_delivery_worktree_what(root),
        why="git does not read this folder as a checkout, so a delivery cannot tell it from the primary checkout it must not write in; a delivery writes and commits only in a worktree git can read",
        how=how,
    )


def _not_the_init_clone(facts: RootFacts, command: str) -> Refusal:
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"the root {facts.root} is not {facts.anchor}, the clone that init took the pre-feature tree from",
        why="the probes judge the change against the tree init recorded; a root swapped after init would judge it against another repository and write records into a clone init never saw",
        how=f"run {command} from {facts.anchor} (or pass --repo-root {facts.anchor}), or start a new workspace by running init inside {facts.root}",
    )


_WORDS: dict[str, Callable[[RootFacts, str], Refusal]] = {
    NOT_A_DELIVERY_WORKTREE: _not_a_delivery_worktree,
    NOT_THE_INIT_CLONE: _not_the_init_clone,
}


def root_refusal(
    facts: RootFacts, *, command: str, table: PreconditionTable
) -> Refusal | None:
    failures = admit(table, _admission_facts(facts))
    if not failures:
        return None
    return _WORDS[failures[0].refusal](facts, command)


@dataclass(frozen=True)
class LaneFacts:
    """repo: the checkout the call names. lane: the lane folder that holds the run's record while the lane is live."""

    repo: str
    lane: str


def lane_checkout_refusal(
    facts: LaneFacts, *, command: str, how: str
) -> Refusal | None:
    """A guarded verb writes the run record, which lives in the private folder of its lane (ADR-CORE-003 Amendment 3, C1
    and C2). It runs only in that lane's own worktree: from any other checkout it would judge or change the run from outside
    the lane, so it refuses before any write, and the line it prints runs from the lane."""
    if facts.repo == facts.lane:
        return None
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=(
            f"{command} runs from {facts.repo}, which is not the lane {facts.lane} that holds the run's record, "
            "so nothing is written"
        ),
        why=(
            "a guarded verb writes the run record, which lives in the private folder of its lane; from another checkout it "
            "would change the run from outside its lane (ADR-CORE-003 Amendment 3, C1 and C2)"
        ),
        how=how,
    )
