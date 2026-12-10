"""The one location table: the rows of the common folders and of each tool, assembled and read (ADR-CORE-003 A1, A5 P15).

LocationTable.of decides whether a set of rows is a valid declaration. A declaration that is not valid is a programming
error: it raises ValueError naming every defect in one pass. A valid table answers the reads a folder needs: the names
from its anchor row down, the row's own segment, its kind, its anchor and its pinned key. The table computes no path: the
caller joins the segments to the anchor folder it holds, so no folder is decided here.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.location.location_kind import LocationKind
from nwcore.domain.location.location_row import (
    PINNED,
    RESOLUTION_ARMS,
    ROOT,
    ROOT_ITSELF,
)


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from nwcore.domain.location.location_row import LocationRow


def _segment_defect(row: LocationRow) -> str | None:
    segment = row.segment
    if segment == "":
        return f"{row.name} has an empty folder name"
    if segment in (".", ".."):
        return f"{row.name} names a relative folder that leaves its parent"
    if "/" in segment or "\\" in segment:
        return f"{row.name} names more than one folder"
    return None


def _pinned_defects(row: LocationRow) -> list[str]:
    if row.pinned_key is None:
        return []
    defects: list[str] = []
    if row.kind not in (LocationKind.CHILD, LocationKind.KEY):
        defects.append(f"{row.name} pins a key but is neither a child nor a key row")
    key = row.pinned_key
    if not key or not all(key.split(".")):
        defects.append(f"{row.name} pins {key!r}, which is not a dotted key name")
    return defects


def _shape_defects(row: LocationRow, rows: Mapping[str, LocationRow]) -> list[str]:
    if row.kind is not LocationKind.CHILD:
        if row.parent is not None:
            return [f"{row.name} is not a child row and names a parent"]
        return []
    defects: list[str] = []
    if row.parent is None:
        defects.append(f"{row.name} is a child row and names no parent")
    elif row.parent not in rows:
        defects.append(
            f"{row.name} names the parent {row.parent}, which no row declares"
        )
    segment = _segment_defect(row)
    if segment is not None:
        defects.append(segment)
    return defects


def _resolution_defects(row: LocationRow) -> list[str]:
    """The arm order of a document folder row: known arms, the root arm last, each arm on the kind it can resolve."""
    if not row.resolution:
        return []
    defects: list[str] = []
    unknown = [arm for arm in row.resolution if arm not in RESOLUTION_ARMS]
    if unknown:
        defects.append(
            f"{row.name} names the resolution arms {unknown}, which the table does not know"
        )
    if row.resolution[-1] not in (ROOT, ROOT_ITSELF):
        defects.append(f"{row.name} must end its resolution with root or root_itself")
    if ROOT in row.resolution and row.kind is not LocationKind.CHILD:
        defects.append(
            f"{row.name} resolves through root with its segments, so it must be a child row"
        )
    if ROOT_ITSELF in row.resolution and row.kind is not LocationKind.KEY:
        defects.append(
            f"{row.name} resolves to the root itself, so it must be a key row"
        )
    if (PINNED in row.resolution) != (row.pinned_key is not None):
        defects.append(
            f"{row.name} names the pinned arm and a pinned key together or neither"
        )
    return defects


def _row_defects(row: LocationRow, rows: Mapping[str, LocationRow]) -> list[str]:
    if not isinstance(row.kind, LocationKind):
        return [f"{row.name} declares an unknown kind {row.kind!r}"]
    return _shape_defects(row, rows) + _pinned_defects(row) + _resolution_defects(row)


def _cycle_defects(rows: Mapping[str, LocationRow]) -> list[str]:
    defects: list[str] = []
    reported: set[frozenset[str]] = set()
    for start in rows:
        seen: list[str] = []
        current: str | None = start
        while (
            current is not None
            and current in rows
            and rows[current].kind is LocationKind.CHILD
        ):
            if current in seen:
                loop = frozenset(seen[seen.index(current) :])
                if loop not in reported:
                    reported.add(loop)
                    defects.append(
                        f"the parents of {_joined(sorted(loop))} form a cycle"
                    )
                break
            seen.append(current)
            current = rows[current].parent
    return defects


def _joined(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


@dataclass(frozen=True)
class LocationTable:
    _rows: Mapping[str, LocationRow]

    @classmethod
    def of(cls, *groups: Iterable[LocationRow]) -> LocationTable:
        """The table of every row of the groups; ValueError naming every defect when the declaration is not valid."""
        rows = [row for group in groups for row in group]
        defects: list[str] = []
        names = [row.name for row in rows]
        for name in sorted({name for name in names if names.count(name) > 1}):
            defects.append(f"{name} is declared by more than one row")
        by_name: dict[str, LocationRow] = {}
        for row in rows:
            by_name.setdefault(row.name, row)
        for row in rows:
            defects.extend(_row_defects(row, by_name))
        defects.extend(_cycle_defects(by_name))
        if defects:
            raise ValueError("the location table is not valid: " + "; ".join(defects))
        return cls(MappingProxyType(by_name))

    def row(self, name: str) -> LocationRow:
        if name not in self._rows:
            raise ValueError(f"the location table declares no row {name!r}")
        return self._rows[name]

    def rows(self) -> tuple[LocationRow, ...]:
        """Every row of the table in declaration order: the read the document kinds are listed from."""
        return tuple(self._rows.values())

    def kind(self, name: str) -> LocationKind:
        return self.row(name).kind

    def segment(self, name: str) -> str:
        """The row's own name below its parent, or its prefix, or its git path name, as its kind gives it."""
        return self.row(name).segment

    def anchor(self, name: str) -> str:
        """The name of the first row above name that is not a child: the folder the caller must supply."""
        current = self.row(name)
        while current.kind is LocationKind.CHILD:
            current = self.row(current.parent or "")
        return current.name

    def segments(self, name: str) -> tuple[str, ...]:
        """The folder names from the anchor row down to name, in order; empty for a row that is an anchor itself."""
        names: list[str] = []
        current = self.row(name)
        while current.kind is LocationKind.CHILD:
            names.append(current.segment)
            current = self.row(current.parent or "")
        return tuple(reversed(names))
