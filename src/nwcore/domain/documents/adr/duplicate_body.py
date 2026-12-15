from __future__ import annotations

from collections.abc import Mapping
from itertools import chain, combinations, groupby, product
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_add import AdrAdd
from nwcore.domain.documents.adr.adr_body_slot import AdrBodySlot
from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.body_relation import BodyRelation, body_relation
from nwcore.domain.documents.adr.body_units import body_units
from nwcore.domain.documents.adr.select_row import select_row
from nwcore.domain.documents.adr.unavailable import Unavailable
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def _adr_body_changed(selected, body, status):
    match selected:
        case Built(value=AdrAdd()) | Built(value=AdrNamed(selector="supersedes")):
            return True
        case Built(value=AdrNamed(selector="key", entry=entry)):
            return body_relation(entry.body, body) == BodyRelation.Different or (
                entry.status == "Proposed" and status == "Accepted"
            )
        case _:
            return False


def _adr_body_slots(specs: AdrSpecs, register, row, index: int):
    if not isinstance(row, Mapping):
        return ()
    body = body_units(specs, row, index)
    selected = select_row(specs, register, row)
    key = (
        selected.value.entry.identity
        if isinstance(selected, Built)
        and isinstance(selected.value, AdrNamed)
        and selected.value.selector == "key"
        else None
    )
    changed = _adr_body_changed(selected, body, row.get("status"))
    return tuple(
        AdrBodySlot(index, name, " ".join(value.split()), changed, key)
        for name, value in zip(specs.section_fields, body[1:], strict=True)
        if not isinstance(value, Unavailable)
    )


def _changed_body_pairs(slots):
    slots = tuple(slots)
    changed = tuple(slot for slot in slots if slot.changed)
    others = tuple(slot for slot in slots if not slot.changed)
    return chain(combinations(changed, 2), product(changed, others))


def duplicate_adr_body_defects(specs: AdrSpecs, register, rows):
    slots = (
        slot
        for index, row in enumerate(rows)
        for slot in _adr_body_slots(specs, register, row, index)
    )
    return tuple(
        adr_defect(
            "InconsistentFacts",
            f"{specs.row_path}[{left.row}].{left.field}, {specs.row_path}[{right.row}].{right.field}",
            "These ADR body slots repeat the same wording up to whitespace, and at least one row is new or changed.",
            specs.wording.wording_guidance,
        )
        for _, group in groupby(
            sorted(slots, key=lambda slot: slot.text), key=lambda slot: slot.text
        )
        for left, right in _changed_body_pairs(group)
        if left.identity != right.identity
    )
