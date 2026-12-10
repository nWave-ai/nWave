"""The ports a record uses: the journal it locks and appends to, the clock it stamps the record with, the one check, and who runs
the judges of the step. judges has no default: a caller states RunDeclaredJudges(mapping) or CheckOwnsJudges() (see
judge_ownership)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.engine.judge_ownership import JudgeOwnership
    from nwcore.engine.record_check import RecordCheck
    from nwcore.ports.journal.journal_store_port import JournalStorePort


@dataclass(frozen=True)
class RecordPorts:
    journal: JournalStorePort
    clock: Callable[[], str]
    check: RecordCheck
    judges: JudgeOwnership
