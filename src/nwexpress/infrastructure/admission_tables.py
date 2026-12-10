"""Reads the admission tables of nwexpress from its flow pack at run time, through nwcore's pack source and file reader.

The pack is the package folder row package.admission; the names it may use are the frozen ones of
configuration/admission_vocabulary. The first request reads the pack and every later request reuses the result, so a run
reads it once; import reads nothing. A pack that does not load is a refusal that names the path and the first defect the
reader found, with WHAT, WHY and HOW.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from nwcore.adapters.file_reader import FileReader
from nwcore.adapters.flow.flow_pack_source import FlowPackSource
from nwcore.domain.flow.precondition import Precondition
from nwcore.domain.flow.precondition_table import PreconditionTable
from nwcore.mode.kind_registry import CORE_KINDS
from nwcore.result.outcome import Built, Refused
from nwexpress.configuration.admission_vocabulary import ADMISSION_VOCABULARY
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.package_paths import PackagePaths


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.flow.flow import Flow


def load_admission_flow(folder: Path) -> Built[Flow] | Refused:
    """The flow of the pack in folder, read through its entry file and checked against the frozen vocabulary."""
    return FlowPackSource(str(folder), FileReader()).load(
        CORE_KINDS, ADMISSION_VOCABULARY
    )


def precondition_table(scope: str) -> PreconditionTable:
    """The rows of one admission scope of the shipped pack, in table order. A scope the pack does not hold is an error."""
    tables = _shipped_tables()
    if scope not in tables:
        raise ValueError(
            f"WHAT: the admission scope '{scope}' is not in the flow pack {PackagePaths.ADMISSION_PACK}. "
            "WHY: an admission point with no rows would admit every root, so an unknown scope is an error and not an empty table. "
            "HOW: name one of the scopes of configuration/admission_vocabulary.py, or add the scope and its rows to the pack."
        )
    return tables[scope]


@functools.cache
def _shipped_tables() -> dict[str, PreconditionTable]:
    outcome = load_admission_flow(PackagePaths.ADMISSION_PACK)
    if isinstance(outcome, Refused):
        first = outcome.defects[0]
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=f"the admission flow pack {PackagePaths.ADMISSION_PACK} does not load: {first.what}",
            why=first.why,
            how=first.how,
        )
    rows: dict[str, list[Precondition]] = {}
    for decl in outcome.value.admits:
        rows.setdefault(decl.scope, []).append(
            Precondition(
                order=decl.order,
                predicate=decl.predicate,
                args=tuple(decl.args),
                refusal=decl.refusal,
            )
        )
    return {
        scope: PreconditionTable(rows=tuple(scope_rows))
        for scope, scope_rows in rows.items()
    }
