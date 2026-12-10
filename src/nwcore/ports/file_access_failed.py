"""A file or lock operation of a verb failed with an operating-system error: the verb stops, and the refusal carries WHAT, WHY and HOW.

Adapters raise it instead of letting an OSError escape. The entry point renders it as the refusal of the call (exit code 1). It is
raised before any write of the operation that failed; a write that started and failed is undone where it can be (see
nwcore.adapters.workspace_writer), and the refusal then says so. A failure to release a lock is LockReleaseFailed
(nwcore.ports.lock_release_failed), raised after the work under the lock. The entry point also renders any other OSError that
reaches it (nwcore.cli.entry), with the same shape."""

from __future__ import annotations

import errno


class FileAccessFailed(Exception):
    def __init__(self, operation: str, path: str, reason: str) -> None:
        self.operation = operation
        self.path = path
        self.reason = reason
        self.what = f"the {operation} of '{path}' failed: {reason}"
        self.why = (
            "the command reads and writes its files only through these operations, and it stops at the first one that fails; "
            "the steps recorded before it stay as they were written"
        )
        self.how = (
            "give the process access to the path (its permissions, its owner, and the folder that holds it), "
            "then run the command again"
        )
        super().__init__(self.what)


def os_reason(error: OSError) -> str:
    """The operating system's words for an error, with its error number, for a WHAT, WHY or HOW line."""
    text = error.strerror or str(error)
    if error.errno is None:
        return text
    return (
        f"{text} (errno {error.errno}, {errno.errorcode.get(error.errno, 'unknown')})"
    )
