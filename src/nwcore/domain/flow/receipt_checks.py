"""The cross-checks of the [[receipt]] rows: the path holds the subject hole once, the four parts name four different members of
the row's record, and each member has the kind its part needs. The entries member is a map whose values are text.

A receipt document holds a subject (text), a window (a record), an anchor (text) and entries (a map of text to text). A row that
names one member for two parts, a member of another kind, or a map whose values are not text would describe a document the
publication cannot write, so the reader refuses it. Each defect is one row and one reason, reported in row order. A row whose
record is unknown is skipped here: the reference check has already refused it.

The path is checked here with the hole replaced by a placeholder segment. The interpolated subject is checked where a location
is made (nwcore.domain.receipt.receipt_contract.ReceiptContract.location_of), because the subject is a value of the document
that only the writer knows.
"""

from __future__ import annotations

import re
from itertools import combinations
from typing import TYPE_CHECKING

from nwcore.domain.flow.schema_defect import schema_defect
from nwcore.paths.local_path import local_path


if TYPE_CHECKING:
    from nwcore.domain.flow.flow_record import FlowRecord
    from nwcore.domain.flow.table_row import TableRow
    from nwcore.result.defect import Defect


HOLE = re.compile(r"\{([^{}]*)\}")
SUBJECT_HOLE = "subject"
PARTS = (
    ("subject", "text"),
    ("window", "record"),
    ("anchor", "text"),
    ("entries", "map"),
)


def check_receipt_rows(
    rows: tuple[TableRow, ...],
    records: tuple[FlowRecord, ...],
    defects: list[Defect],
) -> None:
    by_id = {record.id: record for record in records}
    for row in rows:
        record = by_id.get(row.values.get("record"))
        if record is None:
            continue
        _path_defects(row, defects)
        _distinct_defects(row, defects)
        members = dict(record.spec.members) if record.spec.kind == "record" else {}
        for column, kind in PARTS:
            spec = members.get(row.values.get(column))
            if spec is None:
                continue
            if spec.kind != kind:
                defects.append(_wrong_kind(row, column, spec.kind, kind))
            elif kind == "map" and spec.members[0].kind != "text":
                defects.append(_map_value(row, column, spec.members[0].kind))


def _path_defects(row: TableRow, defects: list[Defect]) -> None:
    path = row.values.get("path", "")
    holes = tuple(HOLE.findall(path))
    if holes != (SUBJECT_HOLE,):
        defects.append(
            schema_defect(
                f"receipt '{row.values.get('id')}' has path '{path}', which must hold the hole {{subject}} exactly once",
                "a receipt document is one file per subject, so its path names the subject once and no other hole",
                "write the path with {subject} once and no other brace hole, such as closes/{subject}.json",
                origin=f"receipt {row.values.get('id')} path holes",
            )
        )
    elif not local_path(path.replace("{" + SUBJECT_HOLE + "}", "subject")):
        defects.append(
            schema_defect(
                f"receipt '{row.values.get('id')}' has path '{path}', which is not a relative path inside the store",
                "a receipt is written under the store's folder, so its path stays inside that folder",
                "write the path relative to the store's folder, without a leading slash or a '..' part",
                origin=f"receipt {row.values.get('id')} path not local",
            )
        )


def _distinct_defects(row: TableRow, defects: list[Defect]) -> None:
    parts = tuple((column, row.values.get(column)) for column, _ in PARTS)
    for (first, name), (second, other) in combinations(parts, 2):
        if name is not None and name == other:
            defects.append(
                schema_defect(
                    f"receipt '{row.values.get('id')}' names member '{name}' as both its {first} and its {second}",
                    "each part of a receipt document is a different member, and one member for two parts would write one of them over the other",
                    f"name a different member of record '{row.values.get('record')}' for {second} or {first}",
                    origin=f"receipt {row.values.get('id')} {first} {second} same member",
                )
            )


def _wrong_kind(row: TableRow, column: str, found: str, wanted: str) -> Defect:
    return schema_defect(
        f"receipt '{row.values.get('id')}' names member '{row.values.get(column)}' as its {column}, which is {found}, not {wanted}",
        f"the {column} of a receipt document must be a {wanted}, and a member of another kind cannot hold it",
        f"name a member of kind {wanted} in the record '{row.values.get('record')}' for the {column}",
        origin=f"receipt {row.values.get('id')} {column} kind",
    )


def _map_value(row: TableRow, column: str, found: str) -> Defect:
    return schema_defect(
        f"receipt '{row.values.get('id')}' names member '{row.values.get(column)}' as its {column}, a map whose values are {found}, not text",
        "each entry of the receipt maps a path to its digest, which is text, so a map of another value kind cannot be written",
        f"declare the value of the map member '{row.values.get(column)}' as text",
        origin=f"receipt {row.values.get('id')} {column} value kind",
    )
