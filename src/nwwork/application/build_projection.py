"""The projection: each feature's derived state, flags and facts, ordered by (rank, id).

Pure: the observations, the generation time and the trunk are given by the shell. Items and epics are
each sorted by (rank, id), which is total because ids are unique.
"""

from nwwork.domain.derivation import derive_state
from nwwork.domain.epic import Epic
from nwwork.domain.feature_id import FeatureId
from nwwork.domain.item_facts import ItemFacts
from nwwork.domain.lane_observation import LaneObservation, Observed
from nwwork.domain.projected_item import ProjectedItem
from nwwork.domain.projection import Projection
from nwwork.domain.work_item import WorkItem


def _project(item: WorkItem, observation: LaneObservation) -> ProjectedItem:
    derived = derive_state(item, observation)
    worktree = observation.worktree if isinstance(observation, Observed) else None
    return ProjectedItem(
        id=item.id.text,
        title=item.title,
        epic=None if item.epic is None else item.epic.text,
        rank=item.rank,
        state=derived.state,
        flags=derived.flags,
        facts=ItemFacts(
            worktree=None if worktree is None else worktree.path,
            worktree_age_h=None if worktree is None else worktree.age_hours,
        ),
    )


def build_projection(
    items: tuple[WorkItem, ...],
    epics: tuple[Epic, ...],
    observations: dict[FeatureId, LaneObservation],
    generated_at: str,
    trunk: str,
) -> Projection:
    projected = sorted(
        (_project(item, observations[item.id]) for item in items),
        key=lambda entry: (entry.rank, entry.id),
    )
    ordered_epics = sorted(epics, key=lambda epic: (epic.rank, epic.id.text))
    return Projection(
        generated_at=generated_at,
        trunk=trunk,
        epics=tuple(ordered_epics),
        items=tuple(projected),
    )
