from __future__ import annotations

from functools import partial, reduce
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.adr_description import describe
from nwcore.domain.documents.adr.adr_key import AdrKey
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.adr_plan import AdrPlan
from nwcore.domain.documents.adr.adr_rank import adr_rank
from nwcore.domain.documents.adr.adr_release import AdrRelease
from nwcore.domain.documents.adr.duplicate_body import duplicate_adr_body_defects
from nwcore.domain.documents.adr.materialize import materialize_adrs
from nwcore.domain.documents.adr.prepare_row import prepare_row
from nwcore.domain.documents.adr.prepared_adr import PreparedAdr
from nwcore.domain.documents.adr.release_defects import release_defects
from nwcore.domain.documents.adr.select_row import select_row
from nwcore.domain.documents.adr.superseded import Superseded
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def prepare_adr(
    specs: AdrSpecs,
    register,
    rows,
    prior_declarations=(),
    release: AdrRelease = AdrRelease(),  # noqa: B008 - a frozen value
):
    rows = specs.normalize_rows(rows, specs.row_path)
    if rows is None:
        rows = []
    if not isinstance(rows, (tuple, list)):
        return checked(
            None,
            (
                adr_defect(
                    "PartInvalid",
                    specs.row_path,
                    "Expected an array.",
                    specs.wording.record_guidance,
                ),
            ),
        )
    everything = tuple(map(describe, register))
    released = frozenset(release.keys)
    refused = release_defects(
        specs,
        everything,
        released,
        frozenset(row["key"] for row in prior_declarations) | frozenset(release.prior),
    )
    identities = tuple(
        entry for entry in everything if entry.identity.text not in released
    )
    entries, declared, _, defects, _ = reduce(
        partial(prepare_row, specs),
        enumerate(rows),
        (identities, (), frozenset(), (), identities),
    )
    retained = frozenset(
        selected.value.entry.identity
        for row in rows
        if isinstance((selected := select_row(specs, identities, row)), Built)
        and isinstance(selected.value, AdrNamed)
        and selected.value.selector == "key"
    ) | frozenset(declared)
    previous_keys = frozenset(row["key"] for row in prior_declarations)
    dropped = tuple(
        adr_defect(
            "AdrDeclarationDropped",
            entry.identity.text,
            specs.wording.dropped_why,
            specs.wording.dropped_how.format(key=entry.identity.text),
        )
        for entry in sorted(identities, key=adr_rank)
        if entry.identity.text in previous_keys
        and entry.status == "Accepted"
        and entry.identity not in retained
        and not any(
            current.identity == entry.identity
            and isinstance(current.status, Superseded)
            for current in entries
        )
    )
    claimed = released | frozenset(release.prior) | frozenset(release.reserved)
    keys = tuple(key for key in map(AdrKey.parse, sorted(claimed)) if key is not None)
    return checked(
        PreparedAdr(lambda: materialize_adrs(specs, AdrPlan(entries, declared, keys))),
        (
            *refused,
            *dropped,
            *defects,
            *duplicate_adr_body_defects(specs, identities, rows),
        ),
    )
