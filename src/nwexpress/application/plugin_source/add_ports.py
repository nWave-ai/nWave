"""The driven ports of one add, held together: the archive fetch, the lock, the account copies, the clock the approval is stamped with and the host skills."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.account_copies import AccountCopies
    from nwexpress.application.plugin_source.approval_clock import ApprovalClock
    from nwexpress.application.plugin_source.archive_fetch import ArchiveFetch
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore


@dataclass(frozen=True)
class AddPorts:
    fetch: ArchiveFetch
    lock: LockStore
    copies: AccountCopies
    clock: ApprovalClock
    skills: HostSkills
