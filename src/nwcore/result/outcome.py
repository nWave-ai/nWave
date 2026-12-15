"""Shared construction outcomes: Built holds a value, Refused holds every independent defect."""

from dataclasses import dataclass
from typing import Generic, TypeVar

from nwcore.result.defect import Defect
from nwcore.result.refusal import Refusal


T = TypeVar("T")


@dataclass(frozen=True)
class Built(Generic[T]):
    value: T


@dataclass(frozen=True)
class Refused:
    refusal: Refusal

    @property
    def defects(self) -> tuple[Defect, ...]:
        return self.refusal.defects
