"""The plan of one add: what it does to the lock and the lock it leaves, or the refusal of it. Pure: equal inputs give equal plans.

The table, over the entry the lock holds for the name (current) and the facts of the fetched archive (fetched):
- the digest a person approves is not the fetched archive digest: refused, before any other row is read;
- no current entry: added, with an approval only when this call asks for one;
- current names the same repository, commit and archive: the same bytes. The first approval stays; an approval is recorded only
  where there is none; otherwise nothing changes;
- current names the same repository and commit with another archive: refused unless this call approves the fetched digest, then
  replaced with that approval;
- current names another commit or another repository: replaced, with an approval only when this call asks for one.
An approval never moves to other bytes: the replaced entry holds the approval of this call or none. Every refusal is decided
here, before an effect runs, so a refused add leaves the lock and the account copy as they were.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from nwexpress.domain.plugin_source.add_change import AddChange
from nwexpress.domain.plugin_source.add_refusal import (
    changed_archive_defect,
    digest_mismatch_defect,
)
from nwexpress.domain.plugin_source.approval import Approval
from nwexpress.domain.plugin_source.refused_change import RefusedChange


if TYPE_CHECKING:
    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_source.approval_request import ApprovalRequest
    from nwexpress.domain.plugin_source.approval_time import ApprovalTime
    from nwexpress.domain.plugin_source.lock_entry import LockEntry
    from nwexpress.domain.plugin_source.plugin_lock import PluginLock


@dataclass(frozen=True)
class PlannedAdd:
    change: AddChange
    lock: PluginLock
    entry: LockEntry

    @classmethod
    def decide(
        cls,
        lock: PluginLock,
        name: PluginName,
        fetched: LockEntry,
        request: ApprovalRequest | None,
        now: ApprovalTime,
    ) -> PlannedAdd | RefusedChange:
        if request is not None and request.digest != fetched.archive_digest:
            return RefusedChange((digest_mismatch_defect(fetched, request),))
        given = None if request is None else Approval(by=request.by, at=now)
        current = lock.entry_for(name)
        if current is not None and current.holds_same_bytes_as(fetched):
            return cls._same_bytes(lock, name, current, given)
        if current is not None and current.same_pin_as(fetched) and given is None:
            return RefusedChange((changed_archive_defect(current, fetched),))
        change = AddChange.ADDED if current is None else AddChange.REPLACED
        return cls._planned(change, lock, name, replace(fetched, approval=given))

    @classmethod
    def _same_bytes(
        cls,
        lock: PluginLock,
        name: PluginName,
        current: LockEntry,
        given: Approval | None,
    ) -> PlannedAdd:
        if current.approval is not None or given is None:
            return cls._planned(AddChange.UNCHANGED, lock, name, current)
        return cls._planned(
            AddChange.APPROVED, lock, name, replace(current, approval=given)
        )

    @classmethod
    def _planned(
        cls, change: AddChange, lock: PluginLock, name: PluginName, entry: LockEntry
    ) -> PlannedAdd:
        return cls(change=change, lock=lock.with_entry(name, entry), entry=entry)
