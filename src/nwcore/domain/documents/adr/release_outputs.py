from __future__ import annotations

import json
from typing import TYPE_CHECKING

from nwcore.domain.documents import output as document_output
from nwcore.domain.documents import output_kind as document_kind
from nwcore.domain.documents.adr.adr_key import AdrKey
from nwcore.domain.documents.adr.filename import released_filename


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from typing import Any


def release_outputs(
    directory: str, rows: Iterable[Mapping[str, Any]]
) -> tuple[document_output.Output, ...]:
    """The reservation file of each released ADR: its key stays claimed after its file is deleted.

    The file keeps the last title, the recorded status (so a supersession chain stays readable) and the
    amendment, in the shared register folder where every feature numbers its ADRs.
    """
    return tuple(
        document_output.Output(
            document_kind.OutputKind.Adr,
            directory + "/" + released_filename(key),
            _text(row),
        )
        for row in rows
        if (key := AdrKey.parse(row["key"])) is not None
    )


def _text(row: Mapping[str, Any]) -> bytes:
    fields = {
        name: row[name]
        for name in ("key", "title", "status", "successor")
        if name in row
    }
    fields["amendment"] = {
        name: row["amendment"][name] for name in ("authority", "reason")
    }
    return (
        json.dumps(fields, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
