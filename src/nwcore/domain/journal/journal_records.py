"""The records of a journal's exact bytes: one JSON object per non-blank line, in the order they were appended.

A line that is not a record is a MalformedJournal naming its line, returned rather than raised: the caller decides how
that outcome is worded. Lines are counted from 1 with blank lines included, so the number is the line of the file.
"""

from __future__ import annotations

import json

from nwcore.domain.journal.malformed_journal import MalformedJournal
from nwcore.domain.journal.record import Record
from nwcore.result.outcome import Built


def parse_records(content: bytes) -> Built[tuple[Record, ...]] | MalformedJournal:
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as error:
        line = content[: error.start].count(b"\n") + 1
        return MalformedJournal(line, f"it is not UTF-8 ({error.reason})")
    records: list[Record] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except ValueError as error:
            return MalformedJournal(number, f"it is not JSON ({error})")
        if not isinstance(data, dict):
            return MalformedJournal(number, "it is not a JSON object")
        try:
            records.append(Record.from_dict(data))
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            return MalformedJournal(number, f"it is not a record ({error!r})")
    return Built(tuple(records))
