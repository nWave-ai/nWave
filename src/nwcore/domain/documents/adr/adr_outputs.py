from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.documents import output as document_output
from nwcore.domain.documents import output_kind as document_kind


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from nwcore.domain.documents.adr.adr_entry import AdrEntry


def adr_outputs(
    register: Iterable[AdrEntry],
    directory: str,
    snapshot: Iterable[Mapping[str, Any]],
    predecessors: Iterable[str] = (),
) -> tuple[document_output.Output, ...]:
    selected = {row["key"] for row in snapshot} | set(predecessors)
    return tuple(
        document_output.Output(
            document_kind.OutputKind.Adr, directory + "/" + entry.path, entry.data
        )
        for entry in register
        if entry.key.text in selected
    )
