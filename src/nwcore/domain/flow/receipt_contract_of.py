"""Reads the contract of one [[receipt]] row of a loaded flow: its path, its layout, and the tool's rules for its subject and wording.

The row supplies the path, the record's members that hold the subject, the window, the anchor and the entries, and the digest
rule. The tool supplies only what a row cannot express, as ReceiptRules: the subject parser, the plain-data rule of the members
and the wording of the shape refusal. A flow with no row of the asked id is refused with WHAT, WHY and HOW.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.receipt.receipt_contract import ReceiptContract
from nwcore.domain.receipt.receipt_layout import ReceiptLayout
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.flow.flow import Flow
    from nwcore.domain.receipt.receipt_rules import ReceiptRules
    from nwcore.result.outcome import Refused


DIGEST_RULE = "sha256"


def receipt_contract_of(
    flow: Flow, receipt_id: str, rules: ReceiptRules
) -> Built[ReceiptContract] | Refused:
    rows = tuple(decl for decl in flow.receipts if decl.id == receipt_id)
    if not rows:
        return checked(
            None,
            [
                Defect(
                    f"the flow pack declares no receipt '{receipt_id}'",
                    "the receipt store takes its document layout from its [[receipt]] row, so the row must exist",
                    f"declare a [[receipt]] row with id '{receipt_id}' in the flow pack",
                )
            ],
        )
    decl = rows[0]
    if decl.digest != DIGEST_RULE:
        return checked(
            None,
            [
                Defect(
                    f"receipt '{receipt_id}' names digest '{decl.digest}', which the store does not compute",
                    f"the store computes {DIGEST_RULE} digests only, so a row naming another rule would describe a receipt it cannot write",
                    f"set the digest of receipt '{receipt_id}' to {DIGEST_RULE}",
                )
            ],
        )
    layout = ReceiptLayout(
        subject=decl.subject,
        scope=decl.window,
        anchor=decl.anchor,
        entries=decl.entries,
        shape_reason=rules.shape_reason,
        subject_of=rules.subject_of,
        plain_data=rules.plain_data,
    )
    return Built(ReceiptContract(decl.path, layout))
