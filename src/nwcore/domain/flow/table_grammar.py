"""The grammar of one flow table: its TOML key, the declaration its rows become, its columns, the columns whose values
must be unique together, and the part of the table a later slice reads (named in the refusal of an unknown key; empty when none)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from nwcore.domain.flow.column import Column


@dataclass(frozen=True)
class TableGrammar:
    name: str
    decl: Any
    columns: tuple[Column, ...]
    keys: tuple[str, ...]
    pending: str = ""
