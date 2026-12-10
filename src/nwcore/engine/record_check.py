"""The check port of a record: the one registered check, which decides the values of a step or refuses it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.journal.journal import Journal
    from nwcore.engine.checked import Checked
    from nwcore.engine.rejected import Rejected
    from nwcore.mode import StepSpec
    from nwcore.result.outcome import Built


class RecordCheck(Protocol):
    def run(
        self,
        step: StepSpec,
        admitted: Mapping[str, Any],
        journal: Journal,
        log: object,
    ) -> Built[Checked] | Rejected: ...
