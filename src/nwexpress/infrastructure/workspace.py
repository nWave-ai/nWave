"""The folders of one run (ADR-CORE-003 Amendment 3): the run record folder (the private lane folder's nwexpress child:
journal, review log, answers, size, examine level, mode, strategy, schema, baseline, kit record), the decision folder (the
feature folder's nwexpress child: REQUEST), and the private folder of the cache (kit, output, probes, lock). Every file is
named by its row of the location table."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.configuration.locations import LOCATIONS


if TYPE_CHECKING:
    from pathlib import Path


def _named(row: str) -> str:
    """The file name a row of the location table gives: its last segment."""
    return LOCATIONS.segments(row)[-1]


class Workspace:
    def __init__(self, directory: Path, state: Path, decision: Path) -> None:
        self.directory = directory
        self.state_directory = state
        self.decision_directory = decision
        self.schema_path = state / _named("git.private.nwexpress.schema")
        self.journal_path = state / _named("git.private.nwexpress.journal")
        self.lock_path = directory / ".lock"
        self.mode_path = state / _named("git.private.nwexpress.mode")
        self.strategy_path = state / _named("git.private.nwexpress.strategy")
        self.baseline_path = state / _named("git.private.nwexpress.baseline")
        self.kit_record_path = state / _named("git.private.nwexpress.kit_record")
        self.pack_directory = state / _named("git.private.nwexpress.pack")
        self.kit_directory = directory / "kit"
        self.kit_skills_directory = self.kit_directory / "skills"
        self.review_path = state / _named("git.private.nwexpress.review")
        self.size_path = state / _named("git.private.nwexpress.size")
        self.size_journal_path = state / _named("git.private.nwexpress.size_journal")
        self.answers_path = state / _named("git.private.nwexpress.answers")
        self.slices_path = state / _named("git.private.nwexpress.slices")
        self.examine_level_path = state / _named("git.private.nwexpress.examine_level")
        self.request_path = decision / _named("feature.nwexpress.request")

    def is_initialized(self) -> bool:
        return self.schema_path.is_file() and self.journal_path.is_file()
