"""The identifier set of a list of item texts: the ids the items open with, each once, in first-occurrence order.

With prefix ids every item must open with an id, and the first item without one is refused, as the coverage check of the
nwexpress wrapper does. Without prefix ids an item without an id is skipped.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.prefixed_item import PrefixedItem


@dataclass(frozen=True)
class IdSet:
    ids: tuple[str, ...]


def is_text_list(value: object) -> bool:
    """A list or tuple whose every element is exactly text; checked by type, so no element is compared or iterated twice."""
    return type(value) in (list, tuple) and all(type(item) is str for item in value)


@total_entry("id_set", "decide_id_set")
def decide_id_set(items: object, prefix_ids: object) -> Decision | Finding:
    if not is_text_list(items):
        return Finding("id_set", "items", "not a list of text")
    if type(prefix_ids) is not bool:
        return Finding("id_set", "prefix_ids", "not a flag")
    found: list[str] = []
    for item in items:
        identifier = PrefixedItem(item).identifier
        if identifier is None:
            if prefix_ids:
                return Finding("id_set", diagnostic_subject(item), "no prefix id")
            continue
        found.append(identifier)
    return Decision(IdSet(tuple(dict.fromkeys(found))))
