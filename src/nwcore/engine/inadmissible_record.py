"""The refusal admission decides: every defect of the submission, as nwcore admission lists them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.refusal import Refusal


@dataclass(frozen=True)
class InadmissibleRecord:
    refusal: Refusal
