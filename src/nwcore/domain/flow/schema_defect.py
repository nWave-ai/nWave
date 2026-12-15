"""The one constructor of a flow pack defect: a WHAT that names the schema, a WHY and a HOW, and an origin that tells it apart."""

from __future__ import annotations

from nwcore.result.defect import Defect


def schema_defect(what: str, why: str, how: str, origin: str) -> Defect:
    return Defect(f"schema is invalid: {what}", why, how, origin=origin)
