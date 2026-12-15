"""The configured trunk as the lane's commit reader needs it: a refused configuration becomes the lane's TrunkUndetermined."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.lane.trunk_undetermined import TrunkUndetermined
from nwexpress.domain.refusal import Refusal
from nwexpress.infrastructure.lane_settings import configured_trunk


if TYPE_CHECKING:
    from pathlib import Path


def configured_trunk_or_undetermined(main: Path, home: Path) -> str | None:
    """configured_trunk, with a refusal of the configuration turned into the lane's TrunkUndetermined and its reason."""
    try:
        return configured_trunk(main, home)
    except Refusal as error:
        raise TrunkUndetermined(f"{error.what}: {error.how or error.why}") from None
