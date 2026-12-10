from __future__ import annotations

from enum import Enum


class OutputKind(str, Enum):
    Handoff = "Handoff"
    Markdown = "Markdown"
    Html = "Html"
    Adr = "Adr"
