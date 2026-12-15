from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.result.checks import checked


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry


def foreign_layout(entry: AdrEntry):
    return checked(
        None,
        (
            adr_defect(
                "AdrForeignLayout",
                entry.path,
                f"Missing layout line or fenced section: {entry.missing}",
                "add a new ADR or migrate the file by hand",
            ),
        ),
    )
