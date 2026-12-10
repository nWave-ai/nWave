"""Typed reads of one TOML table: each read returns the value, or the legacy refusal of the key it names.

Each read mirrors one method of the legacy reader (toml_schema_reader.py), with the same wording and the same
defaults: a missing key reads as the default the legacy reader uses for it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.sizes.size import Size
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Iterable


SIZE_LABELS = tuple(size.value for size in Size)


def read_only_keys(
    table: Any, allowed: frozenset[str], where: str
) -> Built[None] | Refused:
    if not isinstance(table, dict):
        return legacy_refusal(f"{where} must be a table")
    unknown = next((key for key in table if key not in allowed), None)
    if unknown is None:
        return Built(None)
    return legacy_refusal(
        f"{where} has unknown key '{unknown}'; allowed keys: {', '.join(sorted(allowed))}"
    )


def read_text(table: dict[str, Any], key: str) -> Built[str] | Refused:
    value = table.get(key)
    if isinstance(value, str) and value.strip():
        return Built(value)
    return legacy_refusal(f"'{key}' must be a non-empty string")


def read_optional_text(table: dict[str, Any], key: str) -> Built[str | None] | Refused:
    if key not in table:
        return Built(None)
    text = read_text(table, key)
    if isinstance(text, Refused):
        return text
    return Built(text.value)


def read_texts(table: dict[str, Any], key: str) -> Built[tuple[str, ...]] | Refused:
    value = table.get(key, [])
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return Built(tuple(value))
    return legacy_refusal(f"'{key}' must be a list of strings")


def read_flag(table: dict[str, Any], key: str, default: bool) -> Built[bool] | Refused:
    value = table.get(key, default)
    if isinstance(value, bool):
        return Built(value)
    return legacy_refusal(f"'{key}' must be true or false")


def read_number(table: dict[str, Any], key: str) -> Built[int | None] | Refused:
    if key not in table:
        return Built(None)
    value = table[key]
    if isinstance(value, int) and not isinstance(value, bool):
        return Built(value)
    return legacy_refusal(f"'{key}' must be an integer")


def read_csv(table: dict[str, Any], key: str) -> Built[tuple[str, ...]] | Refused:
    if key not in table:
        return Built(())
    raw = read_text(table, key)
    if isinstance(raw, Refused):
        return raw
    return Built(tuple(part.strip() for part in raw.value.split(",") if part.strip()))


def read_sizes(
    table: dict[str, Any], key: str
) -> Built[tuple[Size, ...] | None] | Refused:
    if key not in table:
        return Built(None)
    labels = read_texts(table, key)
    if isinstance(labels, Refused):
        return labels
    unknown = next((label for label in labels.value if label not in SIZE_LABELS), None)
    if unknown is not None:
        return legacy_refusal(
            f"'{key}' names the size '{unknown}', which is not one of {', '.join(SIZE_LABELS)}"
        )
    return Built(tuple(Size(label) for label in labels.value))


def read_tables(table: dict[str, Any], key: str) -> Built[list[Any]] | Refused:
    value = table.get(key, [])
    if isinstance(value, list):
        return Built(value)
    return legacy_refusal(f"'{key}' must be a list of tables")


def phrase_of(names: Iterable[str]) -> str:
    listed = list(names)
    return ", ".join(listed[:-1]) + " or " + listed[-1]
