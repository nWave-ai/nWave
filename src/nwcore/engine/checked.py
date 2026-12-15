"""What the check decided for a record: the values the record stores and the warnings it carries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Checked:
    values: dict[str, Any]
    warnings: tuple[str, ...] = ()
