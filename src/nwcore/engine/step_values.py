"""The admitted values of a step as a judge reads them: value(name) is the value the record admitted for that field.

Every declared field of a step is required, so the record admits a value for each of them; a name the step does not declare is
a programming error and raises KeyError.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class StepValues:
    admitted: Mapping[str, Any]

    def value(self, name: str) -> Any:
        return self.admitted[name]
