"""The stale verb of the engine: the recorded steps that no longer describe the work, as plain data.

Pure over the mode, the journal records and the review value. The next and status verbs live in their own modules,
next_report and status_report, one type per file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.handoff import HandoffView


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.engine.ports import ReviewState
    from nwcore.handoff import RecordedStep
    from nwcore.mode import Mode


def stale_of(
    mode: Mode, records: Iterable[RecordedStep], review: ReviewState
) -> tuple[str, ...]:
    """The recorded steps that no longer describe the work, from the records and the reopened steps of the review value."""
    return HandoffView.fold(mode, None, records, review.reopened).stale()
