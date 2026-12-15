"""The refusal of a closing step while a due step of the declared size is not recorded."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode import Size


@dataclass(frozen=True)
class ClosingIncomplete:
    step_id: str
    size: Size
    missing: tuple[str, ...]
