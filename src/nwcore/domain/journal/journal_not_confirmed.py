"""The journal write of a record is not confirmed by the journal read: the read-back after the append does not end with the entry
just written, or cannot be made. The reader and the writer describe different stores, so the record cannot be trusted to be in
the journal, and no further record is appended. This is a could-not-verify refusal, not a judge's finding."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JournalNotConfirmed:
    step: str
    written: str
    found: str
