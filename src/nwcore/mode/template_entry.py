"""One [[template]] entry of the api = 1 form: its id, syntax, file and appendix ids, as the workflow file declares them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TemplateDecl:
    id: str
    syntax: str | None
    file: str | None
    appendices: tuple[str, ...]
