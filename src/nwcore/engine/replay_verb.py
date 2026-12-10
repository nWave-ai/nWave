"""The replay verb of the engine: the report of one replay as plain data, the steps it replayed and the stale steps it holds
back, decided from the mode, the records after the replay and the reopened steps read by the shell.

The replay itself runs in replay_step under the journal lock; this module decides what the replay reports. It reads
nothing and prints nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.engine.ports import ReviewState
from nwcore.engine.replay_outcome import ReplayOutcome
from nwcore.engine.verbs import stale_of


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nwcore.engine.recorded import Recorded
    from nwcore.handoff import RecordedStep
    from nwcore.mode import Mode


@dataclass(frozen=True)
class ReplayReport:
    replayed: tuple[Recorded, ...]
    held: tuple[str, ...]

    @property
    def outcome(self) -> ReplayOutcome:
        """REPLAYED when a step was replayed; HELD when none was and a stale step is held back; EMPTY otherwise."""
        if self.replayed:
            return ReplayOutcome.REPLAYED
        if self.held:
            return ReplayOutcome.HELD
        return ReplayOutcome.EMPTY


def replay_report(
    mode: Mode,
    replayed: Sequence[Recorded],
    records: Iterable[RecordedStep],
    reopened: Iterable[str],
) -> ReplayReport:
    """The replayed steps as the replay produced them, and the stale steps that remain after them."""
    return ReplayReport(
        replayed=tuple(replayed),
        held=stale_of(mode, records, ReviewState(reopened=frozenset(reopened))),
    )
