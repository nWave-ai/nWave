from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_description import AdrDescription
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.pending_adr import PendingAdr
from nwcore.domain.documents.adr.superseded import Superseded


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_operation_units import AdrOperationUnits


def planned_operation(register, operation: AdrOperationUnits):
    """Evolve selector/status/register units while carrying body availability."""
    selection, body, status, prefix, position, equal = (
        operation.selection,
        operation.body,
        operation.status,
        operation.prefix,
        operation.position,
        operation.equal,
    )
    if isinstance(selection, AdrNamed):
        entry = selection.entry
        if selection.selector == "supersedes":
            successor = equal or AdrDescription(
                PendingAdr(position, prefix), body, status, None
            )
            predecessor = replace(entry, status=Superseded(successor.identity))
            return (
                *(
                    candidate
                    for candidate in register
                    if candidate.identity not in (entry.identity, successor.identity)
                ),
                successor,
                predecessor,
            ), successor.identity
        updated = replace(
            entry,
            body=body if entry.status == "Proposed" else entry.body,
            status=status if entry.status == "Proposed" else entry.status,
        )
        return (
            tuple(
                updated if candidate.identity == entry.identity else candidate
                for candidate in register
            ),
            entry.identity,
        )
    if equal is not None:
        return register, equal.identity
    created = AdrDescription(PendingAdr(position, prefix), body, status, None)
    return (*register, created), created.identity
