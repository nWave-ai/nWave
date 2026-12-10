"""One observed entry of an examination workspace."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkspaceEntry:
    """One entry of an examination workspace as observed: its path, its kind and what it holds."""

    path: str
    kind: str
    content: bytes = b""
    writable: bool = False
