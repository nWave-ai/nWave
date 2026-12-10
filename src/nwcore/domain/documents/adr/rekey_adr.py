from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from nwcore.domain.documents import output as document_output
from nwcore.domain.documents import output_kind as document_kind
from nwcore.domain.documents.adr import adr_key, filename
from nwcore.domain.documents.adr import next_number as adr_next_number
from nwcore.domain.documents.adr import with_status as adr_with_status
from nwcore.text.escaping import escaped


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.domain.documents.adr.rekey import RekeyRegisters


def rekey_adr(  # noqa: PLR0913 - each value is a caller decision: the handoff, the two registers, the key, the destinations, and the two tool callables that snapshot the handoff and build its output set
    current: Any,
    registers: RekeyRegisters,
    key: str,
    destinations: Any,
    brand: Any,
    *,
    snapshot_adrs: Callable[[Any, tuple[Mapping[str, Any], ...]], Any],
    feature_outputs: Callable[[Any, Any, Any, tuple[Any, ...]], Any],
) -> Any:
    """Materialize an admitted rekey, preserving every non-key source region.

    snapshot_adrs(handoff, snapshot) and feature_outputs(handoff, destinations, brand, outputs) are supplied by the
    caller: the handoff snapshot and the feature output set belong to the tool, not to this engine.
    """
    register = registers.lane
    original = next(entry for entry in register if entry.key.text == key)
    successor = registers.successor(original)
    if successor is None:
        assigned = adr_key.AdrKey(
            original.key.prefix,
            adr_next_number.next_number(
                (*register, *registers.trunk), original.key.prefix
            ),
        )
        text = original.data.decode("utf-8")
        renamed = replace(
            original,
            key=assigned,
            path=filename.adr_filename(assigned),
            data=re.sub(
                r"^# \S+ ",
                lambda match: "# " + escaped(assigned.text) + " ",
                text,
                count=1,
            ).encode("utf-8"),
        )
    else:
        renamed = successor
        assigned = successor.key
    updated = (
        renamed,
        *(
            adr_with_status.with_status(entry, "Superseded by " + assigned.text)
            if entry.status == "Superseded by " + key
            else entry
            for entry in register
            if entry.key not in (original.key, assigned)
        ),
    )
    snapshot = tuple(
        {
            **row,
            "key": assigned.text if row["key"] == key else row["key"],
            "status": "Superseded by " + assigned.text
            if row["status"] == "Superseded by " + key
            else row["status"],
        }
        for row in (current.design or {}).get("adrs", ())
    )
    current = snapshot_adrs(current, snapshot)
    changed = (
        entry
        for entry in updated
        if entry is renamed or entry.status == "Superseded by " + assigned.text
    )
    outputs = tuple(
        document_output.Output(
            document_kind.OutputKind.Adr,
            destinations.adr_directory + "/" + entry.path,
            entry.data,
        )
        for entry in changed
    )
    return feature_outputs(current, destinations, brand, outputs)
