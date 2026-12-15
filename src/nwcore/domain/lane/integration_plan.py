"""The plan of integrating a lane: the checkout, the candidate, the lane location and what integration removes."""

from dataclasses import dataclass

from nwcore.domain.lane.candidate import Candidate
from nwcore.domain.lane.checkout import Checkout
from nwcore.domain.lane.disposable import Disposable
from nwcore.domain.lane.location import LaneLocation


@dataclass(frozen=True)
class IntegrationPlan:
    checkout: Checkout
    candidate: Candidate
    location: LaneLocation
    disposable: tuple[Disposable, ...]
    worktree: bool
    branch: str | None
    already_integrated: bool
