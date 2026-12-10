"""The decision of `nwexpress kit status`: it reports the folder in effect, both folders and every differing, missing or extra
skill file, and the exit status 0 when the installed and checkout skills match, 1 otherwise.

The decision is pure. The comparison of the two skill trees and the declared folder come in as values, read by the adapter, and
the report goes out as a value, printed by the adapter.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.domain.kit_status_report import KitStatusReport


if TYPE_CHECKING:
    from nwexpress.domain.kit import TreeComparison


def kit_status_report(
    installed: Path,
    checkout: Path,
    skills_default: Path,
    declared: str | None,
    comparison: TreeComparison,
) -> KitStatusReport:
    if declared is None:
        row = "the installed folder" if skills_default == installed else "the checkout"
        in_effect = skills_default
    else:
        row = "the skills.directory key of the global configuration"
        in_effect = Path(declared)
    lines = [
        f"skills in effect: {in_effect} (from {row})",
        f"installed: {installed}",
        f"checkout: {checkout}",
    ]
    for label, names in (
        ("differs", comparison.differs),
        ("missing", comparison.missing),
        ("extra", comparison.extra),
    ):
        lines.extend(f"{label}: {name}" for name in names)
    lines.append(f"verdict: {'match' if comparison.same else 'differ'}")
    return KitStatusReport(lines=tuple(lines), exit_status=0 if comparison.same else 1)
