"""The JSON document of the projection: schema nwwork.projection, version 1 (ADR-WORK-001 4.4).

The keys and their order are the contract the board reads; a fetch time is absent in this slice.
"""

from nwwork.domain.epic import Epic
from nwwork.domain.projected_item import ProjectedItem
from nwwork.domain.projection import Projection


SCHEMA = "nwwork.projection"
VERSION = 1


def _epic(epic: Epic) -> dict[str, object]:
    return {
        "id": epic.id.text,
        "description": epic.description,
        "goal": epic.goal,
        "rank": epic.rank,
    }


def _item(item: ProjectedItem) -> dict[str, object]:
    return {
        "id": item.id,
        "title": item.title,
        "epic": item.epic,
        "rank": item.rank,
        "state": None if item.state is None else item.state.value,
        "flags": [flag.value for flag in item.flags],
        "facts": {
            "worktree": item.facts.worktree,
            "worktree_age_h": item.facts.worktree_age_h,
            "commit": item.facts.commit,
            "released_tag": item.facts.released_tag,
        },
    }


def encode_projection(projection: Projection) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "generated_at": projection.generated_at,
        "trunk": projection.trunk,
        "epics": [_epic(epic) for epic in projection.epics],
        "items": [_item(item) for item in projection.items],
    }
