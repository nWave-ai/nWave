"""One [[derivation]] row of a flow pack: a value a recipe reads, named by its registered derivation, its slot path, its format
and the placeholder of the template it fills (none when the placeholder is the row's id)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DerivationDecl:
    id: str
    derive: str
    slot: str | None
    format: str
    placeholder: str | None = None
