"""The brief of a mode's declared document: its id and its sections, in the order the document consumes its steps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.engine.brief_section import BriefSection


@dataclass(frozen=True)
class BriefReport:
    document_id: str
    sections: tuple[BriefSection, ...]
