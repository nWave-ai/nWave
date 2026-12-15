"""Read every record of the store, without writing anything and without the store lock.

Every record is decoded by the pure core; every unreadable or malformed record is reported together,
and a store with a defect is refused rather than shown partly. A missing folder is an empty store.
"""

import json
from pathlib import Path

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.strict_json.strict_object import strict_object
from nwwork.domain.epic import Epic
from nwwork.domain.epic_record import decode_epic
from nwwork.domain.item_record import decode_item
from nwwork.domain.work_item import WorkItem


def _read_record(path: Path) -> tuple[object | None, Defect | None]:
    try:
        document = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=strict_object
        )
    except (OSError, ValueError) as error:
        return None, Defect(
            f"RecordUnreadable: {path}",
            f"The record is not a readable JSON object: {error}.",
            f"Repair or remove {path}, then run the command again.",
        )
    return document, None


def _records(folder: Path) -> list[tuple[Path, object | None, Defect | None]]:
    if not folder.is_dir():
        return []
    found: list[tuple[Path, object | None, Defect | None]] = []
    for path in sorted(folder.glob("*.json")):
        document, unreadable = _read_record(path)
        found.append((path, document, unreadable))
    return found


def read_store(
    store: Path,
) -> Built[tuple[tuple[WorkItem, ...], tuple[Epic, ...]]] | Refused:
    defects: list[Defect] = []
    items: list[WorkItem] = []
    for path, document, unreadable in _records(store / "items"):
        if unreadable is not None:
            defects.append(unreadable)
            continue
        decoded = decode_item(document, path.stem)
        if isinstance(decoded, Refused):
            defects.extend(decoded.defects)
        else:
            items.append(decoded.value)
    epics: list[Epic] = []
    for path, document, unreadable in _records(store / "epics"):
        if unreadable is not None:
            defects.append(unreadable)
            continue
        decoded_epic = decode_epic(document, path.stem)
        if isinstance(decoded_epic, Refused):
            defects.extend(decoded_epic.defects)
        else:
            epics.append(decoded_epic.value)
    return checked((tuple(items), tuple(epics)), defects)
