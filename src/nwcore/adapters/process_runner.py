"""The default process runner: it runs an argument list without a shell, merges standard error into the output, stops the
run at its bound, and gives the child the environment the caller states.

A program that cannot start is a start failure: exit code None, a problem that names the program, and no bound. A command
stopped at its bound is a timeout: exit code None, the bound it was given, and a problem that names the bound. The two are
different facts, and a caller tells them apart by the bound alone. Standard input is the null device, so a child never
waits on the caller's terminal. Nothing here reads the environment: None passes the parent's environment to the child.
"""

from __future__ import annotations

import subprocess
import time
from typing import TYPE_CHECKING

from nwcore.checks.command_run import CommandRun


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class ProcessRunner:
    def run(
        self,
        argv: Sequence[str],
        cwd: str,
        *,
        timeout_s: int,
        environment: Mapping[str, str] | None = None,
    ) -> CommandRun:
        command = tuple(argv)
        started = time.monotonic()
        try:
            completed = subprocess.run(
                list(command),
                cwd=cwd,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout_s,
                check=False,
            )
        except OSError as error:
            return CommandRun(
                argv=command,
                exit_code=None,
                duration_s=time.monotonic() - started,
                output="",
                problem=f"could not start {command[0]}: {error.strerror or error}",
            )
        except subprocess.TimeoutExpired as error:
            return CommandRun(
                argv=command,
                exit_code=None,
                duration_s=time.monotonic() - started,
                output=_text(error.output),
                problem=f"timed out after {timeout_s}s",
                timed_out_after=timeout_s,
            )
        return CommandRun(
            argv=command,
            exit_code=completed.returncode,
            duration_s=time.monotonic() - started,
            output=_text(completed.stdout),
        )


def _text(output: bytes | str | None) -> str:
    if output is None:
        return ""
    if isinstance(output, str):
        return output
    return output.decode("utf-8", errors="replace")
