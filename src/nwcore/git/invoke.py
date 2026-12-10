"""The one place that starts git: argv only, the environment the caller states, a limit the caller passes, values out.

A git run that cannot start, or that is stopped at its limit, is a returned value; nothing is raised for it. The
environment is required: the caller states whether git inherits the process environment (None) or a mapping it has
already scrubbed. encoding None returns the output as bytes; a named encoding returns text decoded with it. stdin, when
given, is bytes and is used only with encoding None.
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, overload

from nwcore.git.git_run import GitResult, GitTimedOut, GitUnstarted


if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


@overload
def invoke(
    repository: str | Path | None,
    arguments: tuple[str, ...],
    *,
    environment: Mapping[str, str] | None,
    encoding: None = None,
    timeout: float | None = None,
    stdin: bytes | None = None,
) -> GitResult[bytes] | GitUnstarted | GitTimedOut: ...


@overload
def invoke(
    repository: str | Path | None,
    arguments: tuple[str, ...],
    *,
    environment: Mapping[str, str] | None,
    encoding: str,
    timeout: float | None = None,
    stdin: bytes | None = None,
) -> GitResult[str] | GitUnstarted | GitTimedOut: ...


def invoke(  # noqa: PLR0913 - each of the six values is a declared caller decision: repository, argv, environment, encoding, limit, stdin
    repository: str | Path | None,
    arguments: tuple[str, ...],
    *,
    environment: Mapping[str, str] | None,
    encoding: str | None = None,
    timeout: float | None = None,
    stdin: bytes | None = None,
) -> GitResult[bytes] | GitResult[str] | GitUnstarted | GitTimedOut:
    command = "git " + " ".join(arguments)
    try:
        completed = subprocess.run(
            ["git", *arguments],
            cwd=repository,
            env=environment,
            input=stdin,
            capture_output=True,
            check=False,
            encoding=encoding,
            timeout=timeout,
        )
    except OSError as error:
        return GitUnstarted(command, str(error), error.strerror, error)
    except subprocess.TimeoutExpired as error:
        return GitTimedOut(command, error.timeout)
    return GitResult(completed.returncode, completed.stdout, completed.stderr)
