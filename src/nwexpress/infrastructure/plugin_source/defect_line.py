"""The one line a plugin defect is printed as: WHAT, WHY and HOW, each text shown through shown_defect.

Every verb that refuses a plugin prints its defects with this line, so the check and the add print the same text for the same
defect (the add refusal reuses the check's lines).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.plugin_check.shown_name import shown_defect


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


def defect_line(defect: ManifestDefect) -> str:
    shown = shown_defect(defect)
    return f"WHAT: {shown.what}. WHY: {shown.why}. HOW: {shown.how}"
