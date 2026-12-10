"""The state of one feature, derived from its record and its lane observation (ADR-WORK-001 4.5, the states of this slice).

Precedence, highest first: an unobserved lane withholds the state and raises INDETERMINATE; an
observed worktree is doing; a committed feature is ready; any other feature is backlog. The result is
a function of its two arguments only. The state is None exactly when INDETERMINATE is raised.
"""

from dataclasses import dataclass

from nwwork.domain.flag import Flag
from nwwork.domain.lane_observation import LaneObservation, Observed, Unobserved
from nwwork.domain.state import State
from nwwork.domain.work_item import WorkItem


@dataclass(frozen=True)
class Derivation:
    state: State | None
    flags: tuple[Flag, ...] = ()

    def __post_init__(self) -> None:
        if (self.state is None) != (Flag.INDETERMINATE in self.flags):
            raise ValueError("a state is withheld exactly when INDETERMINATE is raised")


def derive_state(item: WorkItem, observation: LaneObservation) -> Derivation:
    match observation:
        case Unobserved():
            return Derivation(None, (Flag.INDETERMINATE,))
        case Observed(worktree=worktree) if worktree is not None:
            return Derivation(State.DOING)
        case _:
            return Derivation(State.BACKLOG if item.ready_at is None else State.READY)
