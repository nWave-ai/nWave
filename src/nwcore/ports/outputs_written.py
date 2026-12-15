"""The outputs of one publication were written: the value the write reports to its caller, opaque to the core."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class OutputsWritten(Generic[T]):
    value: T
