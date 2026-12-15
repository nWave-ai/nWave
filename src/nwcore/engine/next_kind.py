"""The kind of a record-path state: ready when a step is next, complete when none is next and none remains, waiting otherwise.

Pure: it reads no store and writes no words. The record path folds awaiting and blocked into waiting; the run kind of the
next verb keeps them apart, so this kind is decided here and is not RunKind.
"""

from __future__ import annotations

from enum import StrEnum


class NextKind(StrEnum):
    READY = "ready"
    COMPLETE = "complete"
    WAITING = "waiting"


def next_kind(next_step_id: str | None, remaining: tuple[str, ...]) -> NextKind:
    if next_step_id is not None:
        return NextKind.READY
    if not remaining:
        return NextKind.COMPLETE
    return NextKind.WAITING
