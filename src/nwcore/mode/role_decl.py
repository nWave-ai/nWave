"""One [[role]] table of an api = 1 workflow, read as a value: the role a cycle names, the agents that fill it, its recipe,
the records it keeps and the shortest name it accepts.

Read by RoleDecl.read; a malformed row is a Refused with the remedy of its key. The collector that keeps file order is
api_tables.read_roles.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.mode.api_remedy import with_api_remedy
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.toml_values import (
    read_number,
    read_optional_text,
    read_text,
    read_texts,
)
from nwcore.result.outcome import Built, Refused


ROLE_TABLE = "[[role]]"


@dataclass(frozen=True)
class RoleDecl:
    id: str
    agents: tuple[str, ...]
    recipe: str | None
    records: tuple[str, ...]
    name_min_chars: int | None

    @classmethod
    def read(cls, entry: object) -> Built[RoleDecl] | Refused:
        if type(entry) is not dict:
            return legacy_refusal(f"{ROLE_TABLE} must be a table")
        id_ = with_api_remedy(
            read_text(entry, "id"), ROLE_TABLE, "id", "a non-empty string"
        )
        if isinstance(id_, Refused):
            return id_
        where = f"{ROLE_TABLE} {id_.value}"
        agents = with_api_remedy(
            read_texts(entry, "agents"), where, "agents", "a list of strings"
        )
        if isinstance(agents, Refused):
            return agents
        recipe = with_api_remedy(
            read_optional_text(entry, "recipe"), where, "recipe", "a non-empty string"
        )
        if isinstance(recipe, Refused):
            return recipe
        records = with_api_remedy(
            read_texts(entry, "records"), where, "records", "a list of strings"
        )
        if isinstance(records, Refused):
            return records
        name_min_chars = with_api_remedy(
            read_number(entry, "name_min_chars"),
            where,
            "name_min_chars",
            "a whole number",
        )
        if isinstance(name_min_chars, Refused):
            return name_min_chars
        return Built(
            cls(
                id_.value,
                agents.value,
                recipe.value,
                records.value,
                name_min_chars.value,
            )
        )
