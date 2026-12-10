"""Where the skill directories a run names live: the installed folder, the checkout's folder, and the default between them.

Nothing here reads the environment or the file system at import. The composition root (Cli) computes the installed folder from
the home folder and the default once, and passes the answer where it is used; the skills.directory key of the global
configuration replaces the default when a file sets it (ADR-CORE-003 A2 row 19, D1.5, A4 F6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.infrastructure.package_paths import PackagePaths


if TYPE_CHECKING:
    from pathlib import Path


CHECKOUT_SKILLS = PackagePaths.REPOSITORY / "nWave" / "skills"


def installed_skills(home: Path) -> Path:
    """The skills folder an installation of the agent keeps under the home folder."""
    return home / ".omp" / "agent" / "skills"


def default_skills_directory(installed: Path, checkout: Path) -> Path:
    """The installed skills folder when it exists, else the checkout's: the one decision of the default."""
    return installed if installed.is_dir() else checkout
