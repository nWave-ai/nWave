"""One parsed call as the verb runner reads it: the verb the call names, or None when it names none, and the tool's own parsed
arguments, which the runner passes back to the tool without reading them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VerbCall:
    verb: str | None
    arguments: object
