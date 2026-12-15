"""One declared input of a workflow step, as data: every attribute the legacy field holds, with its default.

The attribute names are the legacy Field's own. Checks on the value a person gives for the field stay in the legacy
package until the cutover; this record carries only what the workflow declares.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.field_kind import FieldKind


@dataclass(frozen=True)
class FieldSpec:
    name: str
    kind: FieldKind
    help: str
    required: bool
    choices: tuple[str, ...]
    min_items: int
    max_items: int | None
    min_chars: int
    expect: str | None
    covers: tuple[str, str] | None
    covers_sentences: str | None
    cross_with: str | None
    categories: tuple[str, ...]
    needs_ids: tuple[str, str] | None
    prefix_ids: bool
    ids: tuple[str, ...]
    evidence_chars: int | None
    decides: tuple[str, str] | None
    contract: str | None
    locator_ids: tuple[str, ...]
    verifies: tuple[tuple[str, str], ...]
    after_craft: bool
    runs_on: str | None
    generated: bool
    predicted_by: tuple[str, str] | None
    decided_by: tuple[str, str] | None
    checked_claims: bool
    review: bool
    must_fail: tuple[str, ...]
    names_tests: bool
    compare_baseline: bool
    fallback: str | None
    required_sizes: frozenset[Size]
    report: str | None
    bound: str | None
    verify: str | None = None
    rows: str | None = None
