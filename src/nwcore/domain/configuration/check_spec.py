"""One entry of the closed check vocabulary: its name, the pure check it names, and the catalog entry it reads.

The check receives the JSON value and the catalog entry the row names (None when the row names none), and returns
Built(value) or a refusal. It opens no file and reads no environment: the table binds the catalog entry before the
reader calls it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class CheckSpec:
    name: str
    check: Callable[[object, object], object]
    limits: str | None = None
