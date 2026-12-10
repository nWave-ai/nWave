"""The adapter that reads the currency label of the refactor step for `nwexpress status`: it reads the workspace's baseline and
asks git, through the refactor currency check, whether the named refactor commits are the last code commits of the history.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane.lane_range import GitRefs
from nwexpress.application import refactor_currency
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.configured_trunk import configured_trunk_or_undetermined


if TYPE_CHECKING:
    from nwexpress.infrastructure.workspace import Workspace


def read_currency_label(workspace: Workspace, names: list[str]) -> str:
    baseline = BaselineStore(workspace).read()
    currency = refactor_currency.check(
        GitRefs(
            str(baseline.top),
            str(baseline.sha),
            configured=configured_trunk_or_undetermined,
        ),
        names,
        Path.home(),
    )
    return currency.label
