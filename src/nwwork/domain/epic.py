"""An epic: the description and the goal that every feature of it serves, with its order."""

from dataclasses import dataclass

from nwwork.domain.epic_id import EpicId


@dataclass(frozen=True)
class Epic:
    id: EpicId
    description: str
    goal: str
    rank: int
