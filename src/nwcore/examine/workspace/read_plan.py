"""A public file the read verb may return."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReadPlan:
    """A public file the read verb may return: its resolved path inside the workspace."""

    path: str
