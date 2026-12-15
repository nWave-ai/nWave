"""The refusal of a legacy workflow: the legacy wording of its first defect, byte for byte, with no HOW of its own.

The legacy reader fills no HOW for a schema defect; the application layer does. The WHY is the one the reader gives.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.checks import refuse


if TYPE_CHECKING:
    from nwcore.result.outcome import Refused


LEGACY_WHY = "every record is checked against the schema copied at init, so a wrong declaration would be enforced wrongly"


def legacy_refusal(message: str) -> Refused:
    return refuse(f"schema is invalid: {message}", LEGACY_WHY, "")
