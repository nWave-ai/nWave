"""A decision a kind accepts: the value it decided. A refusal is a Finding, never a Decision."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class Decision(Generic[T]):
    value: T
