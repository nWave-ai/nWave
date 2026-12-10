"""Turns the defects of a refused template into the nwexpress Refusal the CLI prints, one per refused template.

The nwcore binder and the nwcore template engine both refuse with defects, each carrying WHAT, WHY and HOW. This module
is the one place that keeps every defect's WHAT, and joins each distinct WHY and HOW once.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.result.defect import Defect
    from nwexpress.domain.refusal_id import RefusalId


def refusal_from(defects: Sequence[Defect], refusal_id: RefusalId) -> Refusal:
    return Refusal(
        refusal_id=refusal_id,
        what="; ".join(defect.what for defect in defects),
        why=" ".join(dict.fromkeys(defect.why for defect in defects)),
        how=" ".join(dict.fromkeys(defect.how for defect in defects)),
    )
