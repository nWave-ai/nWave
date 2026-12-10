"""The declared attributes of a field that the generic kinds read: a structural view, so no kind imports the mode package."""

from __future__ import annotations

from typing import Protocol


class KindSpec(Protocol):
    """The attributes a kind reads from a declared field. A declared field record satisfies it by its own attributes."""

    @property
    def name(self) -> str: ...

    @property
    def min_chars(self) -> int: ...

    @property
    def choices(self) -> tuple[str, ...]: ...

    @property
    def prefix_ids(self) -> bool: ...

    @property
    def ids(self) -> tuple[str, ...]: ...

    @property
    def evidence_chars(self) -> int | None: ...
