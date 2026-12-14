"""A flavour is the data one tool declares to open its lanes: the branch prefix, the folder layout, the base rule, whether
the trunk guard and the commit hooks are installed, the storage policy reader, the hook installer and the folders of the
layout. nwcore holds no flavour of its own; each tool builds the value it needs and passes it to open_lane.

A storage reader is a function of the checkout that returns the storage policy or the refusal that says why it cannot be
read. A hook installer is the pre-commit install the composition root supplies, because nwcore imports no default adapter.
Both are called by open_lane at the point of the open where the original sequence used them.

The declaration is checked here by identity and exact type only; no truth test or comparison runs on a declared value.
The trunk name is checked where a base is read from it (plan_lane_open.base_revision), because a trunk is used only by a
trunk-tip flavour.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.lane.open.lane_layout import LaneLayout
from nwcore.lane.open.records import is_path


if TYPE_CHECKING:
    from nwcore.domain.storage.policy import StoragePolicy
    from nwcore.lane.open.base_rule import BaseRule
    from nwcore.lane.open.lane_refused import LaneRefused


StorageReader = Callable[[Path], "StoragePolicy | LaneRefused"]
HookInstaller = Callable[[Path, tuple[str, ...], int], tuple[bool, str]]


@dataclass(frozen=True)
class LaneFlavour:
    branch_prefix: str
    layout: LaneLayout
    base_rule: BaseRule
    trunk: str | None
    guards: bool
    storage: StorageReader | None
    cache: Path | None
    hooks_installer: HookInstaller | None = None
    excludes_lanes: bool = False
    open_limit: int | None = None

    def __post_init__(self) -> None:
        if type(self.branch_prefix) is not str or self.branch_prefix == "":
            raise ValueError(
                "a flavour declares a branch prefix of text that is not empty"
            )
        if self.layout is LaneLayout.DESTINATION and self.cache is None:
            raise ValueError(
                "a flavour whose lane folder lies under the cache folder declares the cache folder"
            )
        if self.cache is not None and not is_path(self.cache):
            raise ValueError("a flavour declares its cache folder as a path")
        if type(self.guards) is not bool:
            raise ValueError(
                "a flavour declares whether the guards are installed as a bool"
            )
        if self.guards and self.hooks_installer is None:
            raise ValueError(
                "a flavour that installs the guards declares the hook installer"
            )
        if self.storage is not None and not callable(self.storage):
            raise ValueError("a flavour declares its storage reader as a callable")
        if self.hooks_installer is not None and not callable(self.hooks_installer):
            raise ValueError("a flavour declares its hook installer as a callable")
        if type(self.excludes_lanes) is not bool:
            raise ValueError(
                "a flavour declares whether the lanes folder is excluded as a bool"
            )
