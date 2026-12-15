"""The schemas the review packet prints its records with: the model summary and the review record, both derived from the handoff
schemas by the one owner of those shapes (nwdes.handoff)."""

from __future__ import annotations

from dataclasses import replace

from nwcore.domain.schema.spec_builders import array
from nwdes import handoff as model


_MODEL_PROPERTY = model.MODEL.index["properties"].members[0]
MODEL_SUMMARY = replace(
    model.MODEL,
    required=("path",),
    members=(
        ("path", model.MODEL.index["path"]),
        (
            "properties",
            array(
                replace(
                    _MODEL_PROPERTY,
                    required=("name",),
                    members=(("name", _MODEL_PROPERTY.index["name"]),),
                )
            ),
        ),
    ),
)
REVIEW_RECORDS = replace(
    model.RECORDS,
    members=tuple(
        (name, array(MODEL_SUMMARY) if name == "models" else spec)
        for name, spec in model.RECORDS.members
    ),
)
