"""One [[receipt]] row of a flow pack: what a publication records, in which record, at which path, under which digest rule.

The row names the record's members that play each part of a receipt document: the subject, the window the receipt covers,
the anchor it was made at, and the entries that map each path to its digest. The path is relative to the store's folder and
holds the subject hole {subject}, so each subject has one document.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptDecl:
    id: str
    record: str
    path: str
    digest: str
    subject: str
    window: str
    anchor: str
    entries: str
