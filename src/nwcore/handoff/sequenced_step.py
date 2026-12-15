"""A record that carries its sequence number, which a pause question names as the record it follows.

The fold accepts any record that has a step name, as before. Only the pause needs the sequence number, so the view checks
for it there, where the need arises, and refuses with WHAT, WHY and HOW when the last record has none.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SequencedStep(Protocol):
    @property
    def seq(self) -> int: ...

    @property
    def step(self) -> str: ...
