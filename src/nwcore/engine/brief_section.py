"""One step of a brief: its id and title, whether the facts record it, and the values its parameters hold."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BriefSection:
    step_id: str
    title: str
    recorded: bool
    parameters: tuple[tuple[str, Any], ...]
