"""The canonical bytes of plain data: sorted members, one per line, UTF-8 without escapes, one final newline.

A record is a mapping the stdlib encoder does not know; it is handed to the encoder as a mapping at the point the
encoder meets it, so no separate pass copies the document first.
"""

import json
from collections.abc import Mapping


def _as_mapping(value):
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def canonical_bytes(value) -> bytes:
    return (
        json.dumps(
            value, sort_keys=True, indent=0, ensure_ascii=False, default=_as_mapping
        )
        + "\n"
    ).encode("utf-8")
