"""The raw values one field table holds, as read from the TOML and before its declaration is checked.

A boundary record, not a domain value: the declaration rules decide whether these values make a field.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.field_kind import FieldKind


@dataclass(frozen=True)
class FieldReading:
    name: str
    kind: FieldKind
    help: str
    required: bool
    choices: tuple[str, ...]
    min_items: int | None
    max_items: int | None
    min_chars: int | None
    expect: str | None
    covers: str | None
    covers_sentences: str | None
    cross_with: str | None
    categories: tuple[str, ...]
    needs_ids: str | None
    prefix_ids: bool
    ids: tuple[str, ...]
    evidence_chars: int | None
    decides: str | None
    contract: str | None
    locator_ids: tuple[str, ...]
    verifies: tuple[str, ...]
    after_craft: bool
    runs_on: str | None
    generated: bool
    predicted_by: str | None
    decided_by: str | None
    checked_claims: bool
    review: bool
    must_fail: tuple[str, ...]
    names_tests: bool
    compare_baseline: bool
    fallback: str | None
    report: str | None
    bound: str | None
    required_sizes: tuple[Size, ...]
    verify: str | None = None
    rows: str | None = None
