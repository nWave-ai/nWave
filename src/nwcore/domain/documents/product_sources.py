"""The two product texts of the project overview, in the order of the product file names."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProductSources:
    """The two product texts in the order of the product file names; None marks an absent file."""

    vision: str | None
    backlog: str | None
