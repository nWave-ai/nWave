"""The epic record file: its exact fields, its encoding and the refusal of any other shape."""

from typing import cast

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.epic import Epic
from nwwork.domain.epic_id import epic_id
from nwwork.domain.refusal_of import refusal_of


SCHEMA = "nwwork.epic"
VERSION = 1
FIELDS = frozenset({"schema", "version", "id", "description", "goal", "rank"})


def encode_epic(epic: Epic) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "id": epic.id.text,
        "description": epic.description,
        "goal": epic.goal,
        "rank": epic.rank,
    }


def _rank_ok(rank: object) -> bool:
    return isinstance(rank, int) and not isinstance(rank, bool) and rank >= 1


def decode_epic(document: object, file_stem: str) -> Built[Epic] | Refused:
    if not (isinstance(document, dict) and set(document) == FIELDS):
        return refusal_of(
            (
                Defect(
                    f"EpicRecordFields: {file_stem}.json",
                    f"An epic record is one object with exactly the fields {sorted(FIELDS)}.",
                    "Write the epic again with nwwork epic add.",
                ),
            )
        )
    defects: list[Defect] = []
    parsed = epic_id(document["id"])
    if isinstance(parsed, Refused):
        defects.extend(parsed.defects)
    elif parsed.value.text != file_stem:
        defects.append(
            Defect(
                f"EpicNameMismatch: {file_stem}.json holds the id {parsed.value.text!r}",
                "An epic is found by its id, so the file name and the id must agree.",
                f"Rename the file to {parsed.value.text}.json or correct its id.",
            )
        )
    if not (
        isinstance(document["description"], str) and isinstance(document["goal"], str)
    ):
        defects.append(
            Defect(
                f"EpicFields: {file_stem}.json",
                "The description and the goal of an epic are text.",
                "Write the epic again with nwwork epic add.",
            )
        )
    if not _rank_ok(document["rank"]):
        defects.append(
            Defect(
                f"InvalidRank: {file_stem}.json holds rank {document['rank']!r}",
                "The rank orders the epics and is a whole number from 1.",
                "Write the epic again with nwwork epic add.",
            )
        )
    if defects or isinstance(parsed, Refused):
        return refusal_of(defects)
    return Built(
        Epic(
            id=parsed.value,
            description=cast("str", document["description"]),
            goal=cast("str", document["goal"]),
            rank=cast("int", document["rank"]),
        )
    )
