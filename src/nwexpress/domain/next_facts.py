"""What `nwexpress next` decides from: the workflow, the run's records, the declared size, the recorded answers, and whether the
run is interactive."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.handoff import PauseAnswer, RecordedStep
    from nwcore.mode import Mode, Size


@dataclass(frozen=True)
class NextFacts:
    workflow: Mode
    records: Sequence[RecordedStep]
    size: Size | None
    answers: Sequence[PauseAnswer]
    interactive: bool
