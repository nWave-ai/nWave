from __future__ import annotations

import json
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.ratified_at import RatifiedAt
    from nwcore.domain.documents.adr.ratifier import Ratifier


def ratification_record(key: AdrKey, ratifier: Ratifier, at: RatifiedAt) -> bytes:
    return (
        json.dumps(
            {"key": key.text, "ratified_at": at.text, "ratified_by": ratifier.name},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")
