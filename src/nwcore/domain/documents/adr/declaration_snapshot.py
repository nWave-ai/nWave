from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from nwcore.domain.documents.adr import foreign_layout as adr_foreign_layout
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry
    from nwcore.domain.documents.adr.specs import AdrSpecs


def declaration_snapshot(
    specs: AdrSpecs, design: object, register: Iterable[AdrEntry]
) -> Built[tuple[Mapping[str, Any], ...]] | Refused:
    """Inspect each produced declaration key, independent of other prior parts."""
    if not isinstance(design, Mapping):
        return Built(())
    rows = design.get("adrs", ())
    keys = tuple(
        row["key"]
        for row in (rows if isinstance(rows, (tuple, list)) else ())
        if isinstance(row, Mapping)
        and isinstance(row.get("key"), str)
        and not specs.check_selector(row["key"], "design.adrs.key")
    )
    entries = {entry.key.text: entry for entry in register}
    missing = tuple(
        Defect(
            f"DanglingReference: {key}",
            "The declared ADR file is absent.",
            "Restore the ADR file or apply a design without this declaration.",
        )
        for key in keys
        if key not in entries
    )
    foreign = tuple(
        defect
        for key in keys
        if key in entries and entries[key].body is None
        for defect in adr_foreign_layout.foreign_layout(entries[key]).defects
    )
    snapshot = tuple(
        MappingProxyType({"key": key, "title": entry.body[0], "status": entry.status})
        for key in keys
        if (entry := entries.get(key)) is not None and entry.body is not None
    )
    return checked(snapshot, (*missing, *foreign))
