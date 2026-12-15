"""The closed run-command port: it runs one argv in a directory within a time bound and returns the run, nothing else."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nwcore.checks.command_run import CommandRun


class CommandRunner(Protocol):
    def run(
        self,
        argv: Sequence[str],
        cwd: str,
        *,
        timeout_s: int,
        environment: Mapping[str, str] | None = None,
    ) -> CommandRun: ...
