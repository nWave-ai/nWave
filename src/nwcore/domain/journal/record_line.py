"""The journal line of one record: its JSON with sorted keys, then one LF, as the bytes an append adds."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.journal.record import Record


def record_line(record: Record) -> bytes:
    return (json.dumps(record.to_dict(), sort_keys=True) + "\n").encode("utf-8")
