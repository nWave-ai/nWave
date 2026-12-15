"""The next state when the interactive mode asks a question that no answer has settled: the run awaits the answer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.handoff.pause import Pause


@dataclass(frozen=True)
class Awaiting:
    pause: Pause
