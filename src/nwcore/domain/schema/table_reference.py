"""A keyed table entry whose key was omitted: the reference the table declares, the identity and the path."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TableReference:
    kind: str
    identity: str
    path: str
