"""The keys and vocabulary of one acceptance table: the row's disposition and its fields, the disposition kind that names
a test, and the wording of a row that names no test and of an empty table."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AcceptanceSchema:
    row_key: str
    covers_key: str
    kind_key: str
    test_key: str
    test_path_key: str
    owner_key: str
    obligations_key: str
    tested_kind: str
    not_tested_label: str
    empty_text: str
