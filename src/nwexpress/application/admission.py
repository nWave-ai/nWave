"""What admitting a delivery root read: the top level it admitted, and the HEAD answers of that top when the pre-feature decision
read them, so a later reader of the same command takes them as a value rather than asking git again (t-1158)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.adapters.head_read import HeadRead
    from nwexpress.domain.root_toplevel import Toplevel


@dataclass(frozen=True)
class Admission:
    toplevel: Toplevel
    head: HeadRead | None
