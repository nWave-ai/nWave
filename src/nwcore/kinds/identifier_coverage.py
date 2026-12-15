"""The identifier kinds: each item opens with a prefix id when the field requires one, and every required id is present.

The first refusal of the items comes first, as the wrapper reported it: an item without a prefix id, then the required
ids that no item opens with. A required id is listed once, in the order the caller gave it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.prefixed_item import PrefixedItem
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nwcore.kinds.kind_spec import KindSpec


def coverage_refusal(
    spec: KindSpec, items: Sequence[str], required: Sequence[str]
) -> FieldRefusal | None:
    present: set[str] = set()
    for item in items:
        identifier = PrefixedItem(item).identifier
        if identifier is None:
            if spec.prefix_ids:
                return FieldRefusal(reason=RefusalReason.NO_PREFIX_ID, rejected=(item,))
            continue
        present.add(identifier)
    return missing_identifiers(present, required)


def missing_identifiers(
    identifiers: Iterable[str], required: Sequence[str]
) -> FieldRefusal | None:
    present = set(identifiers)
    missing = tuple(dict.fromkeys(item for item in required if item not in present))
    if missing:
        return FieldRefusal(reason=RefusalReason.MISSING_IDS, missing=missing)
    return None
