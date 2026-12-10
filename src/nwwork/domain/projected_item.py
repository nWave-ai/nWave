"""One feature as the projection shows it: its record fields, its derived state, its flags and its facts."""

from dataclasses import dataclass

from nwwork.domain.flag import Flag
from nwwork.domain.item_facts import ItemFacts
from nwwork.domain.state import State


@dataclass(frozen=True)
class ProjectedItem:
    id: str
    title: str
    epic: str | None
    rank: int
    state: State | None
    flags: tuple[Flag, ...]
    facts: ItemFacts
