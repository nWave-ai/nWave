"""The scope of a requirements review: the whole feature, judged on its product part (ADR-CORE-004 Q4).

The value carries no field. As for the design review, the requirements review names the feature and no slice, and its record
is runs/review.requirements.json (drafts.DraftKey). It is a value, so it has no effect and no identity beyond its type.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RequirementsScope:
    """The feature-wide scope of a requirements review: no slice, no commit."""
