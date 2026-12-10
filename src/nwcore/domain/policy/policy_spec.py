"""What a policy check is told about its table: the table and field names, the refusal builders and the cover rule."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.policy.policy_entry import PolicyEntry
    from nwcore.domain.policy.policy_refusals import PolicyRefusals
    from nwcore.domain.policy.record_shape import RecordShape
    from nwcore.result.defect import Defect


@dataclass(frozen=True)
class PolicySpec:
    member_table: str
    role_table: str
    member_fields: tuple[str, ...]
    text_fields: tuple[str, ...]
    refusals: PolicyRefusals
    cover_defects: Callable[[PolicyEntry, RecordShape], tuple[Defect, ...]]
