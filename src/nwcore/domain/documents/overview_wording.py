"""The wording the tool injects into the project overview: its file names, the word for a missing fact, the two line rules of a decision file, and its own name and rebuild command."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    import re


@dataclass(frozen=True)
class OverviewWording:
    overview_name: str
    product_files: tuple[str, ...]
    not_stated: str
    title_identifier: re.Pattern[str]
    status_line: re.Pattern[str]
    tool: str
    rerun: str
