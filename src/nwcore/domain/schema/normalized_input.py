"""A normalized document value and the keyed table references its normalization left absent."""

from dataclasses import dataclass

from nwcore.domain.schema.table_reference import TableReference


@dataclass(frozen=True)
class NormalizedInput:
    value: object
    absent_references: tuple[TableReference, ...] = ()
