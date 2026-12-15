"""A report as the judges read it: its state, the reason it is unreadable, the count of its tests, and the payload the caller keeps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar


if TYPE_CHECKING:
    from nwcore.checks.report_state import ReportState


R = TypeVar("R")


@dataclass(frozen=True)
class ReportRead(Generic[R]):
    state: ReportState
    reason: str
    tests: int
    payload: R | None = None
