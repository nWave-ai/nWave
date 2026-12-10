"""The decision to commit a feature to the current release (ready) or to withdraw it (unready).

Ready keeps the first time a feature was committed, so a second ready changes nothing. Unready clears
the commitment. An unknown feature is refused; the caller writes the record only when it changed.
"""

from dataclasses import replace

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.feature_id import feature_id
from nwwork.domain.refusal_of import refusal_of
from nwwork.domain.work_item import WorkItem


def _find(items: tuple[WorkItem, ...], feature_text: str) -> Built[WorkItem] | Refused:
    identifier = feature_id(feature_text)
    if isinstance(identifier, Refused):
        return identifier
    for item in items:
        if item.id == identifier.value:
            return Built(item)
    return refusal_of(
        (
            Defect(
                f"UnknownFeature: {feature_text}",
                "Only a recorded feature can be committed or withdrawn.",
                f"Add the feature first with nwwork add {feature_text} --title TEXT, or check the id in nwwork list.",
            ),
        )
    )


def plan_ready(
    items: tuple[WorkItem, ...], feature_text: str, now: str
) -> Built[WorkItem] | Refused:
    found = _find(items, feature_text)
    if isinstance(found, Refused):
        return found
    item = found.value
    return Built(item if item.ready_at is not None else replace(item, ready_at=now))


def plan_unready(
    items: tuple[WorkItem, ...], feature_text: str
) -> Built[WorkItem] | Refused:
    found = _find(items, feature_text)
    if isinstance(found, Refused):
        return found
    return Built(replace(found.value, ready_at=None))
