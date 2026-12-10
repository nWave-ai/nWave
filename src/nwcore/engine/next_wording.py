"""The words of the next-step text. The caller supplies them; the engine chooses which kind of text a state gets.

A caller implements one method per kind. Each returns the lines it wants printed, in order. The engine never reads what
the lines say, so a caller holds every word of its own flavour.
"""

from __future__ import annotations

from typing import Protocol


class NextWording(Protocol):
    def ready(self, step_id: str) -> tuple[str, ...]: ...

    def complete(self) -> tuple[str, ...]: ...

    def waiting(self, remaining: tuple[str, ...]) -> tuple[str, ...]: ...
