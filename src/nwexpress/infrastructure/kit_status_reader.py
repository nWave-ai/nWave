"""The adapter of `nwexpress kit status`: it reads the installed and checkout skill folders and the declared skills folder, and
hands them to the application's pure report. A folder that cannot be read is refused here, with the how line of the verb.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.kit_command import kit_status_report
from nwexpress.domain.kit import compare_trees
from nwexpress.domain.refusal import Refusal
from nwexpress.infrastructure import declared_tiers
from nwexpress.infrastructure.skill_tree_reader import SkillTreeReader


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.application.how_line import HowLine
    from nwexpress.domain.kit_status_report import KitStatusReport


def read_kit_status(
    installed: Path,
    checkout: Path,
    skills_default: Path,
    home: Path,
    how: HowLine,
) -> KitStatusReport:
    try:
        installed_files = (
            SkillTreeReader().read(installed) if installed.is_dir() else {}
        )
        checkout_files = SkillTreeReader().read(checkout)
    except Refusal as refusal:
        raise refusal.with_how(how.command("kit", "status", "--help"))
    return kit_status_report(
        installed,
        checkout,
        skills_default,
        declared_tiers.skills_directory_declared(home),
        compare_trees(installed_files, checkout_files),
    )
