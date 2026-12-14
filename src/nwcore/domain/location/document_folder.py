"""The folder of one document kind, read from the location table and the configuration values it is given (pure).

The row holds the order: its resolution tuple names the arms tried first to last (see location_row). read(name) gives the
value a configuration key holds for this read: UNDECLARED when no tier sets it, None when a tier sets it but the value
is refused or blank. PINNED gives the pinned key's value when it is a string, refuses with None when the key is refused,
and falls through when undeclared. CONTAINER gives the documents root with the container folder name of the kind below
it, read from the container key, under the same rule. ROOT gives the documents root with the row's segments below it;
ROOT_ITSELF gives the documents root. A root that no tier sets, or that is refused, is the default root. The table
validates that the last arm is ROOT or ROOT_ITSELF, so every kind resolves; the arm order is never written in this module.

The kinds are the rows named with the document prefix: adding a kind is a row, never a code change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.configuration.common_keys import (
    DOCUMENTS_ROOT,
    DOCUMENTS_ROOT_DEFAULT,
)
from nwcore.domain.location.location_row import CONTAINER, PINNED, ROOT_ITSELF


if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from nwcore.domain.location.location_row import LocationRow
    from nwcore.domain.location.location_table import LocationTable


DOCUMENT_ROW_PREFIX = "document."
DOCUMENT_KEY_PREFIX = "documents."


class _Undeclared:
    """The answer of a read for a key no tier sets; a sentinel distinct from every configured value, None included."""

    def __repr__(self) -> str:
        return "UNDECLARED"


UNDECLARED = _Undeclared()


def from_mapping(values: Mapping[str, object]) -> Callable[[str], object]:
    """A read over one flat mapping of configuration values: a key the mapping lacks is UNDECLARED."""
    return lambda name: values.get(name, UNDECLARED)


def kind_row(kind: str) -> str:
    """The name of the location row of a document kind."""
    return DOCUMENT_ROW_PREFIX + kind


def container_key(kind: str) -> str:
    """The configuration key that names the container folder of one document kind under the documents root."""
    return f"{DOCUMENT_KEY_PREFIX}{kind}.container"


def document_kinds(rows: Iterable[LocationRow]) -> tuple[str, ...]:
    """The document kinds the rows declare, in table order: every row named with the document prefix."""
    return tuple(
        row.name[len(DOCUMENT_ROW_PREFIX) :]
        for row in rows
        if row.name.startswith(DOCUMENT_ROW_PREFIX)
    )


def document_folder_keys(rows: Iterable[LocationRow]) -> tuple[str, ...]:
    """The per-kind folder keys the rows pin, in table order: each documents.<kind>.directory that a kind row names."""
    return tuple(
        row.pinned_key
        for row in rows
        if row.name.startswith(DOCUMENT_ROW_PREFIX)
        and row.pinned_key is not None
        and row.pinned_key.startswith(DOCUMENT_KEY_PREFIX)
    )


def document_container_keys(rows: Iterable[LocationRow]) -> tuple[str, ...]:
    """The container keys the rows take: one for each kind row that resolves through the container arm, in table order."""
    return tuple(
        container_key(row.name[len(DOCUMENT_ROW_PREFIX) :])
        for row in rows
        if row.name.startswith(DOCUMENT_ROW_PREFIX) and CONTAINER in row.resolution
    )


def _root(read: Callable[[str], object]) -> str:
    root = read(DOCUMENTS_ROOT)
    return root if isinstance(root, str) else DOCUMENTS_ROOT_DEFAULT


def document_folder(
    table: LocationTable, kind: str, read: Callable[[str], object]
) -> str | None:
    """The folder of the document kind under the values read, or None when its pinned or container key is refused.

    A kind without a row is a programming error.
    """
    row = table.row(kind_row(kind))
    *leading, terminal = row.resolution
    for arm in leading:
        if arm == PINNED:
            pinned = read(row.pinned_key or "")
            if pinned is None:
                return None
            if isinstance(pinned, str):
                return pinned
        if arm == CONTAINER:
            container = read(container_key(kind))
            if container is None:
                return None
            if isinstance(container, str):
                return "/".join((_root(read), container))
    root = _root(read)
    if terminal == ROOT_ITSELF:
        return root
    return "/".join((root, *table.segments(kind_row(kind))))
