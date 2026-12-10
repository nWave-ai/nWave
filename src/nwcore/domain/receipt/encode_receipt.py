"""The bytes of one receipt document: its four members as indented JSON in the layout's order, with a final line feed.

Total: a receipt whose data JSON cannot hold (a set, a cycle, a value nested too deeply, text that is not valid UTF-8) is a
ReceiptEncodeRefused value naming the reason, never an exception.
"""

from __future__ import annotations

import json

from nwcore.domain.receipt.receipt_encode_refused import ReceiptEncodeRefused


def encode_receipt(layout, receipt) -> bytes | ReceiptEncodeRefused:
    names = (layout.subject, layout.scope, layout.anchor, layout.entries)
    if len(set(names)) != len(names):
        return ReceiptEncodeRefused(
            f"the layout names {names} but its four members must be distinct, or one would overwrite another"
        )
    try:
        document = {
            layout.subject: receipt.subject,
            layout.scope: layout.plain_data(receipt.scope),
            layout.anchor: receipt.anchor,
            layout.entries: layout.plain_data(receipt.entries),
        }
        text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
        return text.encode("utf-8")
    except (TypeError, ValueError, RecursionError) as error:
        return ReceiptEncodeRefused(str(error))
