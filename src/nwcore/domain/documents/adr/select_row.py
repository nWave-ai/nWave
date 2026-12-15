from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_add import AdrAdd
from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.adr_key import AdrKey
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.adr_selection_unavailable import (
    AdrSelectionUnavailable,
)
from nwcore.domain.documents.adr.foreign_layout import foreign_layout
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_description import AdrDescription
    from nwcore.domain.documents.adr.specs import AdrSpecs


def select_row(specs: AdrSpecs, register: Iterable[AdrDescription], row):
    """Read only the selector scalar and its current resolved record unit."""
    if not isinstance(row, Mapping):
        return Built(AdrSelectionUnavailable())
    selectors = tuple(name for name in ("key", "supersedes") if name in row)
    if len(selectors) > 1:
        return Built(AdrSelectionUnavailable())
    if not selectors:
        return Built(AdrAdd())
    selector = selectors[0]
    if specs.check_selector(row[selector], selector):
        return Built(AdrSelectionUnavailable())
    entry = next(
        (
            entry
            for entry in register
            if isinstance(entry.identity, AdrKey)
            and entry.identity.text == row[selector]
        ),
        None,
    )
    if entry is None:
        return checked(
            None,
            (
                adr_defect(
                    "DanglingReference",
                    row[selector],
                    "No ADR has this key.",
                    "Use an existing key or add a row without a key.",
                ),
            ),
        )
    if entry.body is None:
        return foreign_layout(entry.original)
    return Built(AdrNamed(selector, entry))
