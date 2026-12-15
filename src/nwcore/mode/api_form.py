"""The step keys that the api = 1 form of a workflow file declares on a [[step]] table, as ADR-CORE-001 section 8.4 lists them:
what a step produces, how its completion and its staleness are read, the template it uses, and its display.

S7 keeps these values on the Mode, keyed by step id (ApiTables.steps), and reads them in no verb: the meaning of each key is the second mode's to decide.
The top-level tables of the form ([reads], [[template]], [[document]]) are in api_tables. An empty ApiForm is what a legacy
workflow carries.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ApiForm:
    produces: tuple[str, ...] = ()
    completion: str | None = None
    stale: str | None = None
    template: str | None = None
    display: str | None = None
