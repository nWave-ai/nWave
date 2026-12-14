"""The approval of a plugin entry: the person who approved the commit and archive digest the entry records, and when."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.approval_time import ApprovalTime
    from nwexpress.domain.plugin_source.approver_name import ApproverName


@dataclass(frozen=True)
class Approval:
    by: ApproverName
    at: ApprovalTime
