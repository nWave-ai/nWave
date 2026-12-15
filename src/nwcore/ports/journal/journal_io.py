"""The operations a journal uses when its caller supplies them: the path-facts kind, the read, the append and the lock.

A journal built without a JournalIO is served by the disk store (nwcore.adapters.journal). A journal built with one reads,
appends and locks only through these operations.

The append carries the digest (nwcore.domain.journal.journal_digest) of the exact content the record was decided on: the sha256 of the
bytes read, which is the empty journal's digest for an absent or empty journal. Every adapter that takes part in the journal must
honour it: append only when the journal's content, read under the lock, has that digest, and raise JournalChanged otherwise,
writing nothing. The engine also reads the journal back after each append (see record_step), so a pair that disagrees is
refused at the record it breaks; the digest is what refuses a reader and a writer on different journals before any write.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.ports.file_content import FileContent
    from nwcore.ports.file_unavailable import FileUnavailable
    from nwcore.ports.lock_port import LockPort
    from nwcore.ports.path_kind import PathKind


@dataclass(frozen=True)
class JournalIO:
    kind: Callable[[str], PathKind]
    read: Callable[[str], FileContent | FileUnavailable]
    append: Callable[[str, bytes, str], None]
    lock: LockPort
