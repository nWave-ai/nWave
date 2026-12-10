"""The evidence kind: the evidence text of an answer has at least the declared number of characters, when one is declared."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.refusal_reason import RefusalReason


if TYPE_CHECKING:
    from nwcore.kinds.kind_spec import KindSpec


def accept_evidence(spec: KindSpec, evidence: str) -> str | FieldRefusal:
    if spec.evidence_chars is None or len(evidence) >= spec.evidence_chars:
        return evidence
    return FieldRefusal(
        reason=RefusalReason.SHORT_EVIDENCE,
        limit=spec.evidence_chars,
        count=len(evidence),
    )
