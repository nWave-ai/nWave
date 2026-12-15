"""The default git adapter: it runs git through the existing invoke function of nwcore.git, which the git port describes.

Each call is passed through unchanged: the same argument tuple, the environment the caller states, the encoding and the
bound. The git module keeps its own callers; this class adds no behaviour of its own.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.git.invoke import invoke


if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from nwcore.git.git_run import GitRun


class GitAdapter:
    def run(  # noqa: PLR0913 - each of the six values is a declared caller decision: repository, argv, environment, encoding, limit, stdin
        self,
        repository: str | Path | None,
        arguments: tuple[str, ...],
        *,
        environment: Mapping[str, str] | None,
        encoding: str | None,
        timeout: float | None,
        stdin: bytes | None,
    ) -> GitRun:
        if encoding is None:
            return invoke(
                repository,
                arguments,
                environment=environment,
                encoding=None,
                timeout=timeout,
                stdin=stdin,
            )
        return invoke(
            repository,
            arguments,
            environment=environment,
            encoding=encoding,
            timeout=timeout,
            stdin=stdin,
        )
