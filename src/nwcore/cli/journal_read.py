"""The records of a workspace's journal, read through the read port, under its lock, and checked line by line before any verb
decides from them or appends to it. The read port decides the content: the path-facts port decides only whether a journal the
port cannot read is absent (no records) or a refusal. A line that is not JSON, is not a record of the shape the engine writes,
or has no line feed refuses the verb."""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING, Any

from nwcore.adapters.file_read import read_content, reason_of
from nwcore.cli.json_funnel import parse_json
from nwcore.cli.workspace_layout import (
    GIVEN_KEYS,
    JOURNAL,
    JOURNAL_LOCK,
    JOURNAL_WHY,
    RECORD_KEYS,
    RECORD_REQUIRED,
    UNTERMINATED_WHY,
)
from nwcore.cli.workspace_shape import kind_refusal, restore_how
from nwcore.domain.journal.record import Record
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.ports.path_kind import PathKind
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.cli.effect_ports import EffectPorts
    from nwcore.ports.file_content import FileContent


def journal_records(
    folder: Path, rerun: str, ports: EffectPorts
) -> Built[tuple[Record, ...]] | Refused:
    path = folder / JOURNAL
    for entry in (path, folder / JOURNAL_LOCK):
        wrong = kind_refusal(entry, "file", rerun, ports)
        if wrong is not None:
            return wrong
    if ports.path_exists.kind(str(path)) in (PathKind.ABSENT, PathKind.LINK):
        return Built(())
    read = read_journal(folder, ports)
    if isinstance(read, FileUnavailable):
        return refuse(
            f"the journal '{path}' cannot be read: {reason_of(read, path)}",
            JOURNAL_WHY,
            restore_how(path, rerun),
        )
    try:
        text = read.data.decode("utf-8")
    except UnicodeDecodeError:
        return refuse(
            f"the journal '{path}' is not UTF-8 text",
            JOURNAL_WHY,
            restore_how(path, rerun),
        )
    if text and not text.endswith("\n"):
        # One record per LF-terminated line. A record appended to a journal without its final LF is glued onto that line, so the
        # journal is damaged (a truncated write), and no verb may read it as valid or append to it.
        return refuse(
            f"the journal '{path}' last line has no line feed",
            UNTERMINATED_WHY,
            unterminated_how(path, rerun),
        )
    records: list[Record] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        parsed = parse_json(
            line, f"the journal '{path}' line {number}", JOURNAL_WHY, rerun, path
        )
        if isinstance(parsed, Refused):
            return parsed
        defect = record_defect(parsed.value)
        if defect is not None:
            return refuse(
                f"the journal '{path}' line {number} is not a record: {defect}",
                JOURNAL_WHY,
                restore_how(path, rerun),
            )
        records.append(Record.from_dict(parsed.value))
    return Built(tuple(records))


def unterminated_how(path: Path, rerun: str) -> str:
    """The HOW of a journal whose final line has no line feed: append the missing line feed (a complete last record is then
    repaired), or restore the journal from a copy kept beforehand; then run the same command again."""
    quoted = shlex.quote(str(path))
    return (
        f"append the missing line feed with printf '\\n' >> {quoted}, "
        f"or restore {quoted} from a copy you keep; then run: {rerun}"
    )


def read_journal(folder: Path, ports: EffectPorts) -> FileContent | FileUnavailable:
    """The bytes of the journal as the read port gives them. A writer creates the lock before it appends, so an absent lock
    means no writer is active: the journal is read without the lock. A present lock is taken shared, through the lock port,
    around the read."""
    lock = folder / JOURNAL_LOCK
    if ports.path_exists.kind(str(lock)) in (PathKind.ABSENT, PathKind.LINK):
        return read_content(ports.read_file, folder / JOURNAL)
    with ports.lock.shared(str(lock)):
        return read_content(ports.read_file, folder / JOURNAL)


def record_defect(data: Any) -> str | None:
    """Why a parsed journal line is not a record of the shape the engine writes, or None when it is one."""
    if not isinstance(data, dict):
        return "it is not an object"
    missing = sorted(RECORD_REQUIRED - set(data))
    if missing:
        return f"it has no '{missing[0]}'"
    extra = sorted(set(data) - RECORD_KEYS)
    if extra:
        return f"it has the key '{extra[0]}', which a record does not have"
    for key in ("seq", "revision"):
        if not whole(data[key]):
            return f"'{key}' is not a whole number"
    for key in ("step", "recorded_at"):
        if not isinstance(data[key], str):
            return f"'{key}' is not text"
    values = data["values"]
    if not isinstance(values, dict) or not all(
        isinstance(name, str) and text_or_texts(value) for name, value in values.items()
    ):
        return "'values' is not an object of text or lists of text"
    if "given" in data:
        given = data["given"]
        if not isinstance(given, dict) or not set(given) <= GIVEN_KEYS:
            return "'given' is not an object with the keys scalars and items"
        for key, pairs in given.items():
            if not isinstance(pairs, list) or not all(
                isinstance(pair, list)
                and len(pair) == 2
                and all(isinstance(part, str) for part in pair)
                for pair in pairs
            ):
                return f"'given.{key}' is not a list of name and value pairs"
    return None


def whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def text_or_texts(value: object) -> bool:
    return isinstance(value, str) or (
        isinstance(value, list) and all(isinstance(item, str) for item in value)
    )
