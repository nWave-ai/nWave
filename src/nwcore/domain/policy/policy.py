"""The checked policy: the members in file order and the members each role is asked for."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.policy.member import Member


@dataclass(frozen=True)
class Policy:
    """The members in file order, and the members each role is asked for, in file order."""

    members: Mapping[str, Member]
    asks: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "members", MappingProxyType(dict(self.members)))
        object.__setattr__(
            self,
            "asks",
            MappingProxyType({name: tuple(asks) for name, asks in self.asks.items()}),
        )

    def covering(self, cover: str) -> tuple[Member, ...]:
        return tuple(
            member for member in self.members.values() if member.cover == cover
        )
