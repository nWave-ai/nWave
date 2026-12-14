"""Reads the worktree listing of the repository into the neutral facts the open limit counts. This is the only place that knows
the layout of the listing git prints (git worktree list --porcelain -z: each field ends in NUL, and an empty field ends a record, so a newline in a path cannot split it); the domain
receives WorktreeFact values and never the text.

A listing that does not start with the main checkout cannot be counted; the reading returns the refusal that says so, and the
caller refuses the open with the listing it could not read. The arguments are checked by their exact type first.
"""

from __future__ import annotations

from posixpath import relpath

from nwcore.domain.arguments.checks import exact_text, items_of, refused_by_value
from nwcore.domain.lane.worktree_fact import WorktreeFact
from nwcore.result.checks import refuse
from nwcore.text.exact_text import ExactText


BRANCH_PREFIX = "refs/heads/"


@refused_by_value
def read_worktree_facts(listing: str, held: tuple) -> tuple[WorktreeFact, ...]:
    """The worktree facts of a listing. held is the names of the branches that hold commits the trunk does not."""
    text = exact_text(listing, "read_worktree_facts", "listing")
    names = frozenset(
        items_of(
            held,
            tuple,
            "read_worktree_facts",
            "held",
            "an exact str",
            lambda item: type(ExactText.admit(item)) is ExactText,
        )
    )
    records = _records(text)
    if not records or any(not _field(record, "worktree ") for record in records):
        return refuse(
            "LaneListingUnreadable: the worktree records",
            "the worktree listing is not the main checkout followed by named worktrees, so the lanes already open cannot be counted",
            "list the worktrees of the repository again; nothing was opened",
        )
    main = _field(records[0], "worktree ")
    facts: list[WorktreeFact] = []
    for position, record in enumerate(records):
        path = _field(record, "worktree ") or ""
        branch = _branch_of(record)
        facts.append(
            WorktreeFact(
                main=position == 0,
                label=relpath(path, main) if position else ".",
                branch=branch,
                locked=any(
                    line == "locked" or line.startswith("locked ") for line in record
                ),
                prunable=any(line.startswith("prunable") for line in record),
                holds=None if branch is None else branch in names,
            )
        )
    return tuple(facts)


@refused_by_value
def branch_names(refs: str) -> tuple[str, ...]:
    """The short names of the local branch refs of a ref listing, in the order the listing gives them."""
    text = exact_text(refs, "branch_names", "refs")
    return tuple(
        line[len(BRANCH_PREFIX) :]
        for line in text.split("\n")
        if line.startswith(BRANCH_PREFIX)
    )


def _records(text: str) -> tuple[tuple[str, ...], ...]:
    records: list[tuple[str, ...]] = []
    current: list[str] = []
    for line in text.split("\0"):
        if line == "":
            if current:
                records.append(tuple(current))
                current = []
            continue
        current.append(line)
    if current:
        records.append(tuple(current))
    return tuple(records)


def _field(record: tuple[str, ...], prefix: str) -> str | None:
    for line in record:
        if line.startswith(prefix):
            return line[len(prefix) :]
    return None


def _branch_of(record: tuple[str, ...]) -> str | None:
    value = _field(record, "branch ")
    if value is None or not value.startswith(BRANCH_PREFIX):
        return None
    return value[len(BRANCH_PREFIX) :]
