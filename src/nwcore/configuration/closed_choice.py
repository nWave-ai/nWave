"""One configuration key that must hold one word of a closed list: the mode that declares it, the key, the words and their meaning."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.configuration.configuration_mode import ConfigurationMode


@dataclass(frozen=True)
class ClosedChoice:
    mode: ConfigurationMode
    key: str
    words: tuple[str, ...]
    meaning: str
