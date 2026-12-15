"""The workspace-write port: every change a verb makes to the workspace, each under a root and confined to it.

write replaces one document; the document writer prefixes its marker, so write is for documents only. append adds one journal
line at the end of one file, and it is the contract that binds every adapter taking part in the journal:

    append(root, relative, body, digest) must add body only when the file's exact bytes have sha256 `digest` (the empty
    journal's digest for an absent or empty file, nwcore.domain.journal.journal_digest.digest_of(b"")). The bytes are the ones the
    engine read; otherwise the adapter raises nwcore.domain.journal.journal_changed.JournalChanged and writes nothing.

The engine also reads the journal back after every append and requires its last entry to be the entry it wrote, through the same
read path. The digest proves that the record was decided on the journal the append writes to; the read-back proves that the
entry is visible through the reader. An adapter that ignores `digest` is outside the first guarantee: it can then append a record
decided on different history, and the read-back refuses it only if the reader does not show the line. Adapters are checked
against the contract by the conformance helper in tests/nwcore_entry/journal_append_contract.py.

write_plain and replace_plain write bytes as they are; replace_plain writes a temporary file and renames it over the target.
create_folder makes a folder with its parents; touch creates an empty file and leaves an existing one. A path that leaves the root
is a programming error of the caller and is refused with ValueError before anything is written. The lock that orders the writes
is not this port's: the caller holds it through the lock port.
"""

from __future__ import annotations

from typing import Protocol


class WorkspaceWritePort(Protocol):
    def write(self, root: str, relative: str, body: bytes) -> None: ...

    def append(self, root: str, relative: str, body: bytes, digest: str) -> None: ...

    def write_plain(self, root: str, relative: str, body: bytes) -> None: ...

    def replace_plain(self, root: str, relative: str, body: bytes) -> None: ...

    def create_folder(self, root: str, relative: str) -> None: ...

    def touch(self, root: str, relative: str) -> None: ...
