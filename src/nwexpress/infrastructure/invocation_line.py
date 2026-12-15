"""The command prefix a user runs nwexpress with: the source on PYTHONPATH and this interpreter, both absolute.

No variable is written as a prefix: the tool reads no environment for its configuration, so the skills folder is the key
skills.directory of the global configuration, never a value the printed line carries (ADR-CORE-003 D1.4, P10).
"""

from __future__ import annotations

import shlex
import sys
from typing import TYPE_CHECKING

from nwexpress.infrastructure.package_paths import PackagePaths


if TYPE_CHECKING:
    from pathlib import Path


class InvocationLine:
    def __init__(self, python: str | None = None, source: Path | None = None) -> None:
        self._python = python or sys.executable
        self._source = source or PackagePaths.SOURCE

    def text(self) -> str:
        module = shlex.join([self._python, "-m", "nwexpress"])
        return f"PYTHONPATH={shlex.quote(str(self._source))} {module}"
