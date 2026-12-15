"""A fetch that brought no archive: its kind, and the status or error text the host gave, which the refusal names."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.fetch_failure import FetchFailure


@dataclass(frozen=True)
class FetchRefused:
    failure: FetchFailure
    detail: str
