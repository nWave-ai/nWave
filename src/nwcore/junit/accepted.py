"""A RED that is accepted: every mapped test failed in the report, with the names and the evidence each one gave."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.junit.evidence import Evidence


@dataclass(frozen=True)
class Accepted:
    failing: tuple[str, ...]
    evidence: tuple[Evidence, ...]
