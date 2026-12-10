from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.domain.documents.adr.wording import AdrWording
    from nwcore.result.defect import Defect
    from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class AdrSpecs:
    """The ADR format and the design row Specs the tool injects.

    Every value of body_units that failed its producer is an Unavailable: the caller converts its own
    unavailable marker at the injection point, so the engine never sees a foreign class.
    """

    prefix_pattern: str
    status_pattern: str
    sections: tuple[str, ...]
    row_path: str
    wording: AdrWording
    check_row: Callable[[object, str], tuple[Defect, ...]]
    check_selector: Callable[[object, str], tuple[Defect, ...]]
    body_units: Callable[[Mapping, str], Mapping[str, object]]
    prefix_input: Callable[[Mapping], Built[str] | Refused]
    status_input: Callable[[Mapping], Built[str] | Refused]
    normalize_rows: Callable[[object, str], object]

    @property
    def section_fields(self) -> tuple[str, ...]:
        return tuple(name.lower() for name in self.sections)
