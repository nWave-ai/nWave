"""The run-command port: it runs one argv in a directory within a time bound and returns the run, which the caller reads.

The run it returns is the value of nwcore.adapters.process_runner; the port names no type from the checks package, so the
entry point can hold the port without importing it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class RunCommandPort(Protocol):
    def run(
        self,
        argv: Sequence[str],
        cwd: str,
        *,
        timeout_s: int,
        environment: Mapping[str, str] | None = None,
    ) -> Any: ...
