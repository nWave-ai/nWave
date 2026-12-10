from __future__ import annotations

from nwcore.result.defect import Defect


def adr_defect(kind: str, field: str, why: str, how: str) -> Defect:
    return Defect(f"{kind}: {field}", why, how)
