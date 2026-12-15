"""A lock could not be released after its block ran: the work under it may already have been written, so the journal may or may
not have changed. The refusal says so; it is a FileAccessFailed, rendered by the entry point like the others."""

from __future__ import annotations

from nwcore.ports.file_access_failed import FileAccessFailed


class LockReleaseFailed(FileAccessFailed):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__("lock release", path, reason)
        self.what = f"the lock of '{path}' could not be released: {reason}"
        self.why = (
            "the work under the lock ran before the release, so a record may already have been written: the journal may or may "
            "not have changed"
        )
        self.how = (
            "read the journal with the read-only verb status before running a write again, and run the command again only if "
            "the step is not recorded"
        )
