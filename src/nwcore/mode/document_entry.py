"""One [[document]] entry of the api = 1 form: its id, kind, the records it consumes, and the reading keys, as the workflow file
declares them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentDecl:
    id: str
    kind: str | None
    consumes: tuple[str, ...]
    history: str | None
    findings: str | None
    facts: tuple[str, ...]
    renderer: str | None
    path_template: str | None
    marker: str | None
    adopt: str | None
