"""The journal engine of nwexpress, opened on the files of one workspace.

This is the only module of nwexpress that constructs the journal engine. The application modules and the size state ask for a
journal here, so the files the engine reads and locks are named in one place and the journal stays one engine.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.journal.jsonl_journal import JsonlJournal
from nwcore.domain.journal.journal_files import JournalFiles


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.infrastructure.workspace import Workspace


def open_journal(journal: Path, lock: Path) -> JsonlJournal:
    return JsonlJournal(JournalFiles(journal=journal, lock=lock))


def run_journal(workspace: Workspace) -> JsonlJournal:
    return open_journal(workspace.journal_path, workspace.lock_path)
