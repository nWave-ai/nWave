from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.remedy import Remedy


@dataclass(frozen=True)
class Defect:
    what: str
    why: str
    how: str
    origin: str = field(default="", kw_only=True)
    remedy: Remedy | None = field(default=None, kw_only=True)
    opt_out: str | None = field(default=None, kw_only=True)

    @property
    def identity(self) -> tuple[str, str]:
        return self.what, self.origin
