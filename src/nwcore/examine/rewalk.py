"""The re-walk set of a repeated examination (ADR-CORE-004 A28, slice X2).

One pure rule, owned here. Over the previous answers, the evidence of each row and the paths the fix changed, a row is
re-walked when it was not met before (unmet, not examined, or new), or when it was met and its evidence is touched by
the fix. A touch is decided from the facts only: a row whose evidence is not known, a row with no evidence, or a fix
whose changed paths are not known is touched, so it is re-walked (GDP-8). Every other row is kept with its earlier
answer.

The rule reads nothing but its arguments and returns a value; it never stores its answer and never reads the fix diff
into what it returns. The caller prints the kept answers and the re-walk list only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


@dataclass(frozen=True)
class RewalkPlan:
    """The rows the next examination walks, in the order of the rows given, and the rows it keeps."""

    rewalk: tuple[str, ...]
    kept: tuple[str, ...]


def touched(files: frozenset[str] | None, changed: frozenset[str] | None) -> bool:
    """Whether a row counts as touched: its evidence is unknown or empty, the changed paths are unknown, or they meet the evidence."""
    if files is None or changed is None or not files:
        return True
    return bool(files & changed)


def rewalk_plan(
    rows: Iterable[str],
    previous: Mapping[str, Mapping],
    evidence: Mapping[str, frozenset[str] | None],
    changed: frozenset[str] | None,
) -> RewalkPlan:
    """The re-walk set of the next examination.

    ``previous`` maps each row identity to its earlier verdict row (its ``verdict`` field is met, unmet or not_examined).
    A row absent from ``previous`` is new and is re-walked. ``evidence`` maps a row to the set of paths its promises
    depend on, or None when those cannot be derived. ``changed`` is the set of paths the fix changed, or None when the
    fix cannot be read.
    """
    rewalk: list[str] = []
    kept: list[str] = []
    for identity in rows:
        prior = previous.get(identity)
        if (
            prior is None
            or prior.get("verdict") != "met"
            or touched(evidence.get(identity), changed)
        ):
            rewalk.append(identity)
        else:
            kept.append(identity)
    return RewalkPlan(tuple(rewalk), tuple(kept))


def broke_passed(
    previous: Mapping[str, Mapping], current: Mapping[str, Mapping]
) -> int:
    """How many rows met in the previous examination are unmet in the current one (A33: broke a passed row)."""
    return sum(
        1
        for identity, row in current.items()
        if row.get("verdict") == "unmet"
        and previous.get(identity, {}).get("verdict") == "met"
    )
