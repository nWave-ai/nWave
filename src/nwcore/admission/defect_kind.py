"""The kinds of defect a record can carry against its step declaration: one kind per structural rule."""

from __future__ import annotations

from enum import Enum


class DefectKind(Enum):
    UNKNOWN_NAME = "unknown_name"
    DUPLICATE = "duplicate"
    SCALAR_FOR_REPEATED = "scalar_for_repeated"
    ITEMS_FOR_SCALAR = "items_for_scalar"
    MISSING = "missing"
    TOO_FEW_ITEMS = "too_few_items"
    TOO_MANY_ITEMS = "too_many_items"
    BLANK_ITEM = "blank_item"
