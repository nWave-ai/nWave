from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.already_accepted import AlreadyAccepted
from nwcore.domain.documents.adr.filename import ratification_filename
from nwcore.domain.documents.adr.foreign_layout import foreign_layout
from nwcore.domain.documents.adr.ratification_record import ratification_record
from nwcore.domain.documents.adr.ratified import Ratified
from nwcore.domain.documents.adr.with_status import with_status
from nwcore.domain.documents.output import Output
from nwcore.domain.documents.output_kind import OutputKind
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry
    from nwcore.domain.documents.adr.ratified_at import RatifiedAt
    from nwcore.domain.documents.adr.ratifier import Ratifier


def ratify_adr(
    entry: AdrEntry, ratifier: Ratifier, at: RatifiedAt, directory: str
) -> Built[Ratified | AlreadyAccepted] | Refused:
    """Decide one ADR file's ratification: only a Proposed file changes, and only its status line."""
    if entry.body is None:
        return foreign_layout(entry)
    path = directory + "/" + entry.path
    if entry.status == "Accepted":
        return Built(AlreadyAccepted(path))
    if entry.status != "Proposed":
        return checked(
            None,
            (
                Defect(
                    f"AdrTransitionInvalid: {entry.key.text}",
                    f"Only a Proposed ADR can be ratified; this ADR reads {entry.status!r}.",
                    "Ratify the ADR that supersedes it, or keep this superseded decision as recorded.",
                ),
            ),
        )
    return Built(
        Ratified(
            (
                Output(
                    OutputKind.Adr,
                    directory + "/" + ratification_filename(entry.key),
                    ratification_record(entry.key, ratifier, at),
                ),
                Output(
                    OutputKind.Adr,
                    path,
                    with_status(entry, "Accepted").data,
                ),
            )
        )
    )
