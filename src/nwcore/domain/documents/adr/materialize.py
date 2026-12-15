from __future__ import annotations

from functools import reduce
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_entry import AdrEntry
from nwcore.domain.documents.adr.adr_key import AdrKey
from nwcore.domain.documents.adr.adr_result import AdrResult
from nwcore.domain.documents.adr.filename import adr_filename
from nwcore.domain.documents.adr.next_number import next_number
from nwcore.domain.documents.adr.pending_adr import PendingAdr
from nwcore.domain.documents.adr.render_adr import render_adr
from nwcore.domain.documents.adr.superseded import Superseded
from nwcore.domain.documents.adr.with_status import with_status
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_plan import AdrPlan
    from nwcore.domain.documents.adr.specs import AdrSpecs


def materialize_adrs(specs: AdrSpecs, plan: AdrPlan):
    """Number and render a fully admitted plan; no semantic refusals remain."""
    existing = tuple(
        entry.identity for entry in plan.entries if isinstance(entry.identity, AdrKey)
    )
    pending = sorted(
        (
            entry.identity
            for entry in plan.entries
            if isinstance(entry.identity, PendingAdr)
        ),
        key=lambda identity: identity.position,
    )

    def number(keys, identity):
        key = AdrKey(
            identity.prefix,
            next_number((*existing, *plan.released, *keys.values()), identity.prefix),
        )
        return {**keys, identity: key}

    numbered = reduce(number, pending, {})

    def key(identity):
        return numbered[identity] if isinstance(identity, PendingAdr) else identity

    def materialize(entry):
        status = entry.status
        if isinstance(status, Superseded):
            target = status.successor
            status = "Superseded by " + (
                target if isinstance(target, str) else key(target).text
            )
        original = entry.original
        if original is not None and entry.body == original.body:
            return (
                original if status == original.status else with_status(original, status)
            )
        assigned = key(entry.identity)
        path = original.path if original is not None else adr_filename(assigned)
        row = {
            "title": entry.body[0],
            "status": status,
            **dict(zip(specs.section_fields, entry.body[1:], strict=True)),
        }
        return AdrEntry(
            assigned, path, render_adr(specs, assigned, row), entry.body, status
        )

    current = tuple(map(materialize, plan.entries))
    declared = tuple(dict.fromkeys(key(identity) for identity in plan.declared))
    return Built(
        AdrResult(
            MappingProxyType({entry.path: entry.data for entry in current}),
            tuple(
                MappingProxyType(
                    {
                        "key": entry.key.text,
                        "title": entry.body[0],
                        "status": entry.status,
                    }
                )
                for identity in declared
                for entry in current
                if entry.key == identity
            ),
            current,
        )
    )
