"""The git port: one git run with the repository, the argument tuple, the environment the caller states, the encoding,
the bound and the stdin bytes. It returns the run; it raises nothing for a run that cannot start or is stopped."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from nwcore.git.git_run import GitRun


class GitPort(Protocol):
    def run(  # noqa: PLR0913 - each of the six values is a declared caller decision: repository, argv, environment, encoding, limit, stdin
        self,
        repository: str | Path | None,
        arguments: tuple[str, ...],
        *,
        environment: Mapping[str, str] | None,
        encoding: str | None,
        timeout: float | None,
        stdin: bytes | None,
    ) -> GitRun: ...
