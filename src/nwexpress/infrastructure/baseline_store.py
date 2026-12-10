"""Reads and writes the baseline record of a workspace as JSON, and builds the change every reader judges from it.

The record names the repository top and the base commit. The run record is outside the repository's work tree (ADR-CORE-003
Amendment 3), so the change is read whole.
"""

from __future__ import annotations

import json

from nwcore.adapters.lane.git_diff_reader import GitDiff
from nwexpress.domain.baseline import Baseline
from nwexpress.infrastructure.workspace import Workspace


class BaselineStore:
    def __init__(self, workspace: Workspace) -> None:
        self._workspace = workspace
        self._path = workspace.baseline_path

    def write(self, baseline: Baseline) -> None:
        self._path.write_text(
            json.dumps(baseline.to_value(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def read(self) -> Baseline:
        if not self._path.is_file():
            return Baseline.unavailable(
                "the workspace has no baseline record; it was initialized before baselines existed"
            )
        return Baseline.from_value(json.loads(self._path.read_text(encoding="utf-8")))


def change_of(baseline: Baseline, *, working: bool) -> GitDiff:
    """The change from the baseline to the repository (one helper for every reader)."""
    return GitDiff(str(baseline.top), str(baseline.sha), working=working)
