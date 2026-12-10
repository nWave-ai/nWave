from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_add import AdrAdd
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.adr_operation_units import AdrOperationUnits
from nwcore.domain.documents.adr.adr_selection_unavailable import (
    AdrSelectionUnavailable,
)
from nwcore.domain.documents.adr.body_units import body_units
from nwcore.domain.documents.adr.equal_adr import equal_adr
from nwcore.domain.documents.adr.plan_operation import planned_operation
from nwcore.domain.documents.adr.recorded_adr import recorded_adr
from nwcore.domain.documents.adr.select_row import select_row
from nwcore.domain.documents.adr.selector_required import selector_required_defects
from nwcore.domain.documents.adr.superseded import Superseded
from nwcore.domain.documents.adr.transition import (
    immutable_body_defects,
    successor_defects,
    transition_defects,
)
from nwcore.domain.documents.adr.unavailable import Unavailable
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def prepare_row(specs: AdrSpecs, state, indexed):
    register, declared, unavailable, defects, identities = state
    index, row = indexed
    shape = specs.check_row(row, f"{specs.row_path}[{index}]")
    # A refused operation cannot erase the immutable reg:K lookup units.
    selected = select_row(specs, identities, row)
    problems = (*shape, *(selected.defects if isinstance(selected, Refused) else ()))
    if isinstance(selected, Refused) or isinstance(
        selected.value, AdrSelectionUnavailable
    ):
        return register, declared, unavailable, (*defects, *problems), identities
    selection = selected.value
    if isinstance(selection, AdrNamed):
        if selection.entry.identity in unavailable:
            return register, declared, unavailable, (*defects, *problems), identities
        selection = AdrNamed(
            selection.selector,
            next(
                entry
                for entry in register
                if entry.identity == selection.entry.identity
            ),
        )
    body = body_units(specs, row, index)
    status = specs.status_input(row)
    prefix_input = specs.prefix_input(row)
    prefix = (
        prefix_input.value
        if isinstance(prefix_input, Built)
        else Unavailable(prefix_input.defects[0])
    )
    transition = (
        transition_defects(specs, selection, status.value, index)
        if isinstance(status, Built)
        else ()
    )
    immutable = immutable_body_defects(selection, body, specs.wording.immutable_how)
    superseding = isinstance(selection, AdrNamed) and selection.selector == "supersedes"
    equal = (
        equal_adr(
            register,
            prefix,
            body,
            selection.entry if superseding else None,
            unavailable,
        )
        if isinstance(selection, AdrAdd) or superseding
        else Built(None)
    )
    recorded = (
        recorded_adr(register, selection.entry)
        if superseding and isinstance(selection.entry.status, Superseded)
        else None
    )
    successor = (
        successor_defects(
            selection, equal.value if isinstance(equal, Built) else recorded
        )
        if superseding and isinstance(status, Built) and status.value == "Accepted"
        else ()
    )
    selector_required = selector_required_defects(
        identities, selection, prefix, body, f"{specs.row_path}[{index}]"
    )
    problems = (*problems, *transition, *immutable, *successor, *selector_required)
    if (
        not isinstance(status, Built)
        or transition
        or immutable
        or successor
        or selector_required
    ):
        blocked = (
            unavailable | {selection.entry.identity}
            if isinstance(selection, AdrNamed)
            else unavailable
        )
        return register, declared, blocked, (*defects, *problems), identities
    # With an unproduced body, every admissible replay keeps its recorded successor.
    matched = equal.value if isinstance(equal, Built) else recorded
    current, identity = planned_operation(
        register,
        AdrOperationUnits(selection, body, status.value, prefix, index, matched),
    )
    return (
        current,
        (*declared, identity),
        unavailable,
        (*defects, *problems),
        identities,
    )
