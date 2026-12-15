"""What a person asks an add to record: the archive digest they approve and their name, always together.

A digest without a name, or a name without a digest, is not a request: the two flags are read into one value or refused, so the
decision of an add never meets half an approval.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.approver_name import ApproverName
    from nwexpress.domain.plugin_source.archive_digest import ArchiveDigest


@dataclass(frozen=True)
class ApprovalRequest:
    digest: ArchiveDigest
    by: ApproverName
