from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.adr_key import AdrKey
from nwcore.domain.documents.adr.adr_named import AdrNamed
from nwcore.domain.documents.adr.body_relation import BodyRelation, body_relation
from nwcore.domain.documents.adr.superseded import Superseded, decode_status


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def transition_defects(specs: AdrSpecs, selection, status, index: int):
    decoded = decode_status(status)
    if isinstance(decoded, Superseded):
        if (
            isinstance(selection, AdrNamed)
            and selection.selector == "key"
            and selection.entry.status == decoded
        ):
            return ()
        return (
            adr_defect(
                "AdrTransitionInvalid",
                selection.entry.identity.text
                if isinstance(selection, AdrNamed)
                else f"{specs.row_path}[{index}].status",
                "A superseded status can only repeat the successor already recorded by the selected ADR.",
                specs.wording.status_guidance,
            ),
        )
    if not isinstance(selection, AdrNamed) or selection.selector != "supersedes":
        return ()
    if (
        selection.entry.status == "Accepted"
        or isinstance(selection.entry.status, Superseded)
    ) and status == "Accepted":
        return ()
    return (
        adr_defect(
            "AdrTransitionInvalid",
            selection.entry.identity.text,
            "Only an accepted ADR can be superseded by an accepted successor.",
            "Accept the predecessor and successor or add an independent ADR.",
        ),
    )


def immutable_body_defects(selection, body, how):
    if not isinstance(selection, AdrNamed) or selection.selector != "key":
        return ()
    if (
        selection.entry.status == "Proposed"
        or body_relation(selection.entry.body, body) != BodyRelation.Different
    ):
        return ()
    return (
        adr_defect(
            "AdrAcceptedImmutable",
            selection.entry.identity.text,
            "An accepted or superseded ADR body cannot change.",
            how,
        ),
    )


def successor_defects(selection, successor):
    if not isinstance(selection.entry.status, Superseded):
        return ()
    recorded = selection.entry.status.successor
    if successor is not None and (
        recorded == successor.identity
        or (
            isinstance(successor.identity, AdrKey)
            and recorded == successor.identity.text
        )
    ):
        return ()
    return (
        adr_defect(
            "AdrTransitionInvalid",
            selection.entry.identity.text,
            "A superseded ADR already names its immutable successor.",
            "Replay the recorded successor unchanged, or supersede that accepted successor.",
        ),
    )
