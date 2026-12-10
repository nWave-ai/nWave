"""The refusal builders a policy check calls: the caller words each sentence and locates each defect."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.policy.policy_entry import PolicyEntry
    from nwcore.result.defect import Defect


@dataclass(frozen=True)
class PolicyRefusals:
    not_toml: Callable[[Exception], Defect]
    unknown_table: Callable[[str], Defect]
    not_table: Callable[[PolicyEntry], Defect]
    section_not_table: Callable[[str, object], Defect]
    not_member: Callable[[PolicyEntry], Defect]
    no_verb: Callable[[PolicyEntry], Defect]
    text: Callable[[PolicyEntry, str], Defect]
    minimum: Callable[[PolicyEntry], Defect]
    unknown_member_key: Callable[[PolicyEntry, str], Defect]
    asks_not_list: Callable[[PolicyEntry], Defect]
    duplicate_ask: Callable[[PolicyEntry, str], Defect]
    undeclared_ask: Callable[[PolicyEntry, str], Defect]
    unknown_role_key: Callable[[PolicyEntry, str], Defect]
