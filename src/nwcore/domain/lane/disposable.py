"""A path of the lane that integration may delete: one the rebuildable rules or the declared patterns cover."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Disposable:
    path: str
