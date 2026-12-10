"""The refusal of a step the declared size skips, with the steps that size makes due."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode import Size


@dataclass(frozen=True)
class StepNotDue:
    step_id: str
    size: Size
    due: tuple[str, ...]
