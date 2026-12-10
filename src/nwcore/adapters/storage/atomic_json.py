"""Reads and writes a JSON document; a write is atomic, so a reader sees the old document or the new one, never a part of the new one.

The document is written by the engine's one atomic write (write_atomic), so a crash leaves the target as it was.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from nwcore.adapters.atomic_writes import write_atomic


if TYPE_CHECKING:
    from pathlib import Path


def read_json(path: Path) -> Any:
    """The parsed document, or None when the file does not exist."""
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, document: Any) -> None:
    write_atomic(
        path, (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
