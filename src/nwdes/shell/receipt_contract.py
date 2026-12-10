"""The close receipt's store contract at the shell: the flow pack the package ships, read once, and the path each role's document takes.

The pack is read through the default file reader when a receipt is first needed. The pack ships with the package, so a pack
that does not load is a defect of the installation, and it is raised rather than returned as a refusal of one verb.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from nwcore.adapters.file_reader import FileReader
from nwcore.adapters.flow.load_receipt_contract import load_receipt_contract
from nwcore.domain.receipt.receipt_rules import ReceiptRules
from nwcore.domain.receipt.subject_refused import SubjectRefused
from nwcore.result.outcome import Refused
from nwdes import handoff as model
from nwdes.commits import Role


RECEIPT_FLOW = Path(__file__).resolve().parents[1] / "flow" / "close"
RECEIPT_ID = "close"


def _role_value(value) -> str | SubjectRefused:
    try:
        return Role(value).value
    except ValueError as error:
        return SubjectRefused(str(error))


@cache
def receipt_contract():
    """The close receipt's contract: its store path with the subject hole, and the document layout its row declares."""
    loaded = load_receipt_contract(
        str(RECEIPT_FLOW),
        FileReader(),
        RECEIPT_ID,
        ReceiptRules(
            shape_reason="A close receipt needs scope, HEAD and path digests.",
            subject_of=_role_value,
            plain_data=model.to_data,
        ),
    )
    if isinstance(loaded, Refused):
        raise RuntimeError(
            "the shipped close receipt flow pack is invalid: "
            + "; ".join(f"{defect.what}: {defect.why}" for defect in loaded.defects)
        )
    return loaded.value


def receipt_path(locations, role: str) -> str:
    """The receipt's path under nwdes's private folder. The subject domain is the Role enum, whose every value the
    contract confines to the folder (a test pins this); a value outside it is a broken shipped contract."""
    location = receipt_contract().location_of(role)
    if location is None:
        raise ValueError(
            f"the close receipt of '{role}' has no location inside the store: the subject is not one safe path segment"
        )
    return locations.directory + "/" + location
