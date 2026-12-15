"""The marker a test run writes into the RAM temporary folder it makes: the runner that owns the folder and the floor it was placed under.

Pure. The runner writes this document and the storage admission reads it back; this module is the one place its file name
and its shape are written. A document that does not have this shape is no marker: the folder it sits in is not a test root.
"""

from __future__ import annotations

from dataclasses import dataclass


MARKER_FILE_NAME = "nwave-test-root.json"
MARKER_SCHEMA = 1
MARKER_OWNER = "nwave-ai tests run"


@dataclass(frozen=True)
class RamTestRootMarker:
    """The process that owns a RAM temporary folder, and the free memory in mebibytes that folder was placed under."""

    owner_pid: int
    min_free_mib: int

    def to_document(self) -> dict[str, object]:
        return {
            "schema": MARKER_SCHEMA,
            "owner": MARKER_OWNER,
            "owner_pid": self.owner_pid,
            "min_free_mib": self.min_free_mib,
        }

    @classmethod
    def from_document(cls, document: object) -> RamTestRootMarker | None:
        """The marker a document holds, or None when the document is not one this schema writes."""
        if type(document) is not dict:
            return None
        if (
            document.get("schema") != MARKER_SCHEMA
            or document.get("owner") != MARKER_OWNER
        ):
            return None
        owner_pid = document.get("owner_pid")
        min_free_mib = document.get("min_free_mib")
        if type(owner_pid) is not int or type(min_free_mib) is not int:
            return None
        if owner_pid < 1 or min_free_mib < 0:
            return None
        return cls(owner_pid=owner_pid, min_free_mib=min_free_mib)
