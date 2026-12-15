"""One location row as data: its name, its kind, its segment, the row it sits below, its pinned key and its resolution (ADR-CORE-003 D1.1, A1).

A row holds strings and nothing else. It opens no file, reads no environment and names no tool: a tool's rows are
given by the tool's own package, and the tool word of a folder belongs to that package.

pinned_key names the configuration key that gives the complete folder of a child row.

resolution is the order in which a document kind's folder is tried, as data: a tuple of arm names, tried first to last.
PINNED takes the value of pinned_key when a tier sets it and refuses (None) when the value is refused; CONTAINER takes
the documents root with the container folder name of the kind below it, read from the container key, when a tier sets
it, and refuses (None) when that value is refused; ROOT takes the documents root with the row's segments below it;
ROOT_ITSELF takes the documents root. A row that is not a document folder has an empty resolution. A document folder row
ends with ROOT or ROOT_ITSELF, so every such row resolves.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.location.location_kind import LocationKind


PINNED = "pinned"
CONTAINER = "container"
ROOT = "root"
ROOT_ITSELF = "root_itself"
RESOLUTION_ARMS = (PINNED, CONTAINER, ROOT, ROOT_ITSELF)


@dataclass(frozen=True)
class LocationRow:
    name: str
    kind: LocationKind
    segment: str = ""
    parent: str | None = None
    pinned_key: str | None = None
    resolution: tuple[str, ...] = ()
