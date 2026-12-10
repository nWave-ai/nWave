"""The facts of a declared path on Windows: each directory before the last name, and the last name."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.paths.component_fact import ComponentFact


@dataclass(frozen=True)
class WindowsFacts:
    """The facts of a declared path on Windows: each directory before the last name, and the last name."""

    directories: tuple[ComponentFact, ...]
    final: ComponentFact
    final_is_program: bool
