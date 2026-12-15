"""The stored line of each review event: its kind and its parts. A part that holds its default is left out, so a line
written before that part existed is read and written unchanged."""

from __future__ import annotations

from dataclasses import MISSING
from typing import TYPE_CHECKING, Any

from nwcore.review.answer_record import Answer
from nwcore.review.carried_review import Carried
from nwcore.review.floor_finding import FloorFinding
from nwcore.review.review_note import ReviewNote
from nwcore.review.review_observation import ReviewObservation
from nwcore.review.review_packet import Packet
from nwcore.review.review_verdict import Verdict


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.review.review_log import Event


KINDS: dict[str, type] = {
    "packet": Packet,
    "verdict": Verdict,
    "answer": Answer,
    "note": ReviewNote,
    "observation": ReviewObservation,
    "finding": FloorFinding,
    "carried": Carried,
}


def to_value(event: Event) -> dict[str, Any]:
    """The stored line of an event; a part that holds its default is left out, so a line written before that part existed is unchanged."""
    kind = next(name for name, shape in KINDS.items() if isinstance(event, shape))
    fields = type(event).__dataclass_fields__
    return {
        "kind": kind,
        **{
            name: getattr(event, name)
            for name in fields
            if fields[name].default is MISSING
            or getattr(event, name) != fields[name].default
        },
    }


def from_value(value: Mapping[str, Any]) -> Event | None:
    """The event a stored line holds, or None when the line is not one of the kinds with all its parts."""
    shape = KINDS.get(str(value.get("kind")))
    if shape is None:
        return None
    fields = shape.__dataclass_fields__
    if any(name not in value for name in fields if fields[name].default is MISSING):
        return None
    return shape(**{name: value[name] for name in fields if name in value})
