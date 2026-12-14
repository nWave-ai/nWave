"""What an examine verb reads from the host it runs on: the caller's environment and the directory of the workspace records."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ExamineContext:
    """The environment of the caller (read once, at the shell edge) the records directory of this checkout, or None, and whether the process was started from a terminal (a person at a keyboard)."""

    environment: Mapping[str, str]
    records: str | None = None
    interactive: bool = False
