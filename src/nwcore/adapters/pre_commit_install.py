"""Starts pre-commit to install the commit-msg and pre-commit hooks of a work tree: the one process the commit hook check
starts outside git. The process is bounded by the timeout the caller gives and its stdin is the null device.
"""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


def install(
    root: Path, hook_types: tuple[str, ...], timeout: float
) -> tuple[bool, str]:
    """Runs python -m pre_commit install -t <type> for each hook type in root; returns success and the output text."""
    arguments = tuple(argument for hook in hook_types for argument in ("-t", hook))
    completed = subprocess.run(
        [sys.executable, "-m", "pre_commit", "install", *arguments],
        cwd=root,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        check=False,
    )
    return completed.returncode == 0, (completed.stdout + completed.stderr).strip()
