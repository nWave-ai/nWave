"""The facts git reports about one delivery, read by infrastructure and passed to the pure decision.

dirty holds every path with a change that is not ignored (tracked or untracked); untracked is the subset that git does not
track. A tracked change is never admitted; an untracked path is admitted only by the rebuildable rules, the same rule that
admits an ignored path.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReclaimFacts:
    dirty: tuple[str, ...]
    ignored: tuple[str, ...]
    unintegrated: tuple[str, ...]
    merges: tuple[str, ...]
    checked_out_in: tuple[str, ...]
    untracked: tuple[str, ...] = ()
