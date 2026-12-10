"""The digest of each output a typed write generated: None for a path that has no bytes."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.journal.journal_digest import digest_or_none
from nwcore.record.record import Record


if TYPE_CHECKING:
    from nwcore.domain.documents.output_set import OutputSet


def generated_digests(published: OutputSet) -> Record:
    return Record(
        (output.path, digest_or_none(output.data)) for output in published.outputs
    )
