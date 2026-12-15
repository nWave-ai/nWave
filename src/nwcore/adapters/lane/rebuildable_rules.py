"""The built-in rebuildable rules of a lane: the data file beside this module, read once per call.

Every lane verb that removes a lane judges its ignored and untracked paths with these rules and with the disposable patterns
its configuration declares, so one data file serves every lane verb alike. The declared patterns are added by the caller
through RebuildableRules.with_patterns.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.domain.lane.reclaim_rules import RebuildableRules


DATA_FILE = Path(__file__).with_name("rebuildable_caches.txt")


def builtin_rules() -> RebuildableRules:
    """The rules of the data file alone: the ones a user without any configuration still needs."""
    return RebuildableRules.of(
        line.strip()
        for line in DATA_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )
