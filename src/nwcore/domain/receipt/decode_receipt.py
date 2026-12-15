"""Reads one receipt document: its bytes become a Receipt, or a ReceiptMalformed value naming why. Total over any bytes.

A document is refused when it is not JSON (including text nested too deeply to parse), when it lacks a member, when the layout
refuses its subject, or when a member has the wrong kind. Nothing is raised for these: each is a value with its reason.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

from nwcore.domain.receipt.receipt import Receipt
from nwcore.domain.receipt.receipt_malformed import ReceiptMalformed
from nwcore.domain.receipt.subject_refused import SubjectRefused
from nwcore.paths.local_path import local_path
from nwcore.record.freeze import freeze


def decode_receipt(layout, raw: bytes) -> Receipt | ReceiptMalformed:
    try:
        document = json.loads(raw)
    except (ValueError, RecursionError) as error:
        return ReceiptMalformed(str(error))
    try:
        subject = document[layout.subject]
    except (KeyError, TypeError) as error:
        return ReceiptMalformed(str(error))
    named = layout.subject_of(subject)
    if isinstance(named, SubjectRefused):
        return ReceiptMalformed(named.reason)
    try:
        scope = document[layout.scope]
        anchor = document[layout.anchor]
        entries = document[layout.entries]
    except (KeyError, TypeError) as error:
        return ReceiptMalformed(str(error))
    if not (
        isinstance(scope, Mapping)
        and isinstance(anchor, str)
        and isinstance(entries, Mapping)
        and all(
            isinstance(name, str) and local_path(name) and isinstance(digest, str)
            for name, digest in entries.items()
        )
    ):
        return ReceiptMalformed(layout.shape_reason)
    return Receipt(named, freeze(scope), anchor, freeze(entries))
