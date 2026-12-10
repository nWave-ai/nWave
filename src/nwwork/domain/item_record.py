"""The feature record file: its exact fields, its encoding and the refusal of any other shape.

A record holds planning facts only. A block is refused, because no verb of this slice sets it and a
block nobody maintains would be shown as a fact.
"""

from typing import cast

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.epic_id import EpicId, epic_id
from nwwork.domain.feature_id import FeatureId, feature_id
from nwwork.domain.refusal_of import refusal_of
from nwwork.domain.work_item import WorkItem


SCHEMA = "nwwork.item"
VERSION = 1
FIELDS = frozenset(
    {
        "schema",
        "version",
        "id",
        "title",
        "text",
        "epic",
        "size",
        "rank",
        "aliases",
        "ready",
        "block",
    }
)
SIZES = ("S", "M", "L")


def encode_item(item: WorkItem) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "id": item.id.text,
        "title": item.title,
        "text": item.text,
        "epic": None if item.epic is None else item.epic.text,
        "size": item.size,
        "rank": item.rank,
        "aliases": list(item.aliases),
        "ready": None if item.ready_at is None else {"at": item.ready_at},
        "block": None,
    }


def _shape_defects(document: dict[str, object], file_stem: str) -> list[Defect]:
    defects: list[Defect] = []
    if document.get("schema") != SCHEMA or document.get("version") != VERSION:
        defects.append(
            Defect(
                f"UnknownRecord: schema {document.get('schema')!r} version {document.get('version')!r}",
                f"The record is read only as {SCHEMA} version {VERSION}.",
                "Write the record again with the nwwork verb that owns it.",
            )
        )
    extra = sorted(set(document) - FIELDS)
    missing = sorted(FIELDS - set(document))
    if extra or missing:
        defects.append(
            Defect(
                f"RecordFields: {file_stem}.json holds {sorted(document)}",
                f"A record holds exactly the fields {sorted(FIELDS)}; extra {extra}, missing {missing}.",
                "Remove the extra fields and add the missing ones, or write the record again with nwwork.",
            )
        )
    if document.get("block") is not None:
        defects.append(
            Defect(
                f"BlockSet: {file_stem}.json sets the block field",
                "No verb of this slice sets a block, so a block here would be a fact nobody maintains.",
                "Clear the block field to null, or wait for the slice that owns blocks.",
            )
        )
    return defects


def _id_result(
    document: dict[str, object], file_stem: str
) -> tuple[FeatureId | None, list[Defect]]:
    result = feature_id(document.get("id"))
    if isinstance(result, Refused):
        return None, list(result.defects)
    if result.value.text != file_stem:
        return None, [
            Defect(
                f"RecordNameMismatch: {file_stem}.json holds the id {result.value.text!r}",
                "A record is found by its id, so the file name and the id must agree.",
                f"Rename the file to {result.value.text}.json or correct its id.",
            )
        ]
    return result.value, []


def _epic_result(document: dict[str, object]) -> tuple[EpicId | None, list[Defect]]:
    value = document.get("epic")
    if value is None:
        return None, []
    result = epic_id(value)
    if isinstance(result, Refused):
        return None, list(result.defects)
    return result.value, []


def _rank_defects(document: dict[str, object], file_stem: str) -> list[Defect]:
    rank = document.get("rank")
    if isinstance(rank, int) and not isinstance(rank, bool) and rank >= 1:
        return []
    return [
        Defect(
            f"InvalidRank: {file_stem}.json holds rank {rank!r}",
            "The rank orders the features of an epic and is a whole number from 1.",
            "Write the record again with nwwork, which assigns the rank.",
        )
    ]


def _size_defects(document: dict[str, object], file_stem: str) -> list[Defect]:
    size = document.get("size")
    if size is None or size in SIZES:
        return []
    return [
        Defect(
            f"InvalidSize: {file_stem}.json holds size {size!r}",
            "The size is S, M or L when it is set.",
            "Set the size to S, M or L, or to null.",
        )
    ]


def _ready_result(
    document: dict[str, object], file_stem: str
) -> tuple[str | None, list[Defect]]:
    ready = document.get("ready")
    if ready is None:
        return None, []
    if (
        isinstance(ready, dict)
        and set(ready) == {"at"}
        and isinstance(ready["at"], str)
    ):
        return ready["at"], []
    return None, [
        Defect(
            f"InvalidReady: {file_stem}.json holds ready {ready!r}",
            'The ready field is null or an object with the single key "at" holding a UTC time.',
            'Write ready as {"at": "2026-11-19T10:00:00Z"} or as null.',
        )
    ]


def _text_defects(document: dict[str, object], file_stem: str) -> list[Defect]:
    defects: list[Defect] = []
    for name in ("title", "text"):
        if not isinstance(document.get(name), str):
            defects.append(
                Defect(
                    f"InvalidField: {file_stem}.json holds {name} {document.get(name)!r}",
                    f"The {name} of a feature is text.",
                    f"Write the {name} as text.",
                )
            )
    return defects


def _aliases_defects(document: dict[str, object], file_stem: str) -> list[Defect]:
    aliases = document.get("aliases")
    if isinstance(aliases, list) and all(isinstance(alias, str) for alias in aliases):
        return []
    return [
        Defect(
            f"InvalidAliases: {file_stem}.json holds aliases {aliases!r}",
            "Aliases are a list of texts, the old ids that name the feature.",
            "Write aliases as a list of texts, or as an empty list.",
        )
    ]


def decode_item(document: object, file_stem: str) -> Built[WorkItem] | Refused:
    if not isinstance(document, dict):
        return refusal_of(
            (
                Defect(
                    f"RecordNotAnObject: {file_stem}.json",
                    "A record is one JSON object.",
                    "Write the record again with nwwork.",
                ),
            )
        )
    fields: dict[str, object] = dict(document)
    identifier, id_defects = _id_result(fields, file_stem)
    epic, epic_defects = _epic_result(fields)
    ready_at, ready_defects = _ready_result(fields, file_stem)
    defects = [
        *_shape_defects(fields, file_stem),
        *id_defects,
        *epic_defects,
        *_rank_defects(fields, file_stem),
        *_size_defects(fields, file_stem),
        *ready_defects,
        *_text_defects(fields, file_stem),
        *_aliases_defects(fields, file_stem),
    ]
    if defects:
        return refusal_of(defects)
    if identifier is None:
        raise ValueError("a record without defects has a valid id")
    return Built(
        WorkItem(
            id=identifier,
            title=cast("str", fields["title"]),
            text=cast("str", fields["text"]),
            epic=epic,
            size=cast("str | None", fields["size"]),
            rank=cast("int", fields["rank"]),
            aliases=tuple(cast("list[str]", fields["aliases"])),
            ready_at=ready_at,
        )
    )
