"""Run each declared verification command through the run-command port, in order, in a directory, under a bound.

Each command is split into words the way a shell splits them, and the words are the argv that runs: no shell, and no
program name written here. A command that cannot be split, is empty, cannot start, or runs past the bound makes the
result False; a non-zero exit is not a failure here, because a failing identity is read from the report.
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from nwcore.ports.run_command_port import RunCommandPort


def run_declared(
    commands: Sequence[str],
    cwd: str | Path,
    *,
    runner: RunCommandPort,
    timeout_s: int,
) -> bool:
    for command in commands:
        try:
            argv = shlex.split(command)
        except ValueError:
            return False
        if not argv:
            return False
        run = runner.run(argv, str(cwd), timeout_s=timeout_s)
        if run.exit_code is None:
            return False
    return True
