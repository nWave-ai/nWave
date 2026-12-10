from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry


def with_status(entry: AdrEntry, status: str) -> AdrEntry:
    text = entry.data.decode("utf-8")
    rewritten = re.sub(
        r"(^[^\r\n]*(?:\r\n|\r|\n))Status: [^\r\n]*",
        lambda match: match[1] + "Status: " + status,
        text,
        count=1,
    )
    return replace(entry, data=rewritten.encode("utf-8"), status=status)
