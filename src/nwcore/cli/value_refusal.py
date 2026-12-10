"""The value check's refusal of one parameter: the Defect nwcore's value owner reported, its origin the parameter's name."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


@dataclass(frozen=True)
class ValueRefusal:
    defect: Defect
