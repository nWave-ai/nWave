"""One defect of a record against its declaration, carried as a shared contract Defect with its kind and facts.

The text of WHAT, WHY and HOW belongs to the caller that words the refusal. Here the WHAT names the rule decided and
the field it concerns, so a Refusal built from these defects keeps one defect per identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.admission.defect_kind import DefectKind


@dataclass(frozen=True)
class FieldDefect(Defect):
    kind: DefectKind = field(kw_only=True)
    count: int = field(default=0, kw_only=True)
    rejected: tuple[str, ...] = field(default=(), kw_only=True)

    @classmethod
    def of(
        cls,
        kind: DefectKind,
        name: str,
        *,
        count: int = 0,
        rejected: tuple[str, ...] = (),
    ) -> FieldDefect:
        return cls(
            what=f"{kind.value} of field '{name}'",
            why="",
            how="",
            origin=name,
            kind=kind,
            count=count,
            rejected=rejected,
        )
