"""The result of one git call, a sum type: GitRun is GitResult (git started and exited), GitUnstarted (git could not
be started) or GitTimedOut (git was stopped at its limit). GitNotRun is the base of the two variants that have no exit
code, so a caller can test for "did not run" with one class.

The sum type and its variants share one file, as the layout rule requires. Plain classes with __slots__ rather than
dataclasses: a dataclass generated code at import time, and the first git call of every process paid for it. Every
field is set once in the constructor; assigning or deleting a field raises AttributeError.
"""

from __future__ import annotations

from typing import Generic, TypeVar


Output = TypeVar("Output", bytes, str)


def _refuse_change(value: object, name: str) -> AttributeError:
    return AttributeError(f"{type(value).__name__}.{name} is immutable")


class GitNotRun:
    __slots__ = ("command",)

    command: str

    def __init__(self, command: str) -> None:
        object.__setattr__(self, "command", command)

    def __setattr__(self, name: str, value: object) -> None:
        raise _refuse_change(self, name)

    def __delattr__(self, name: str) -> None:
        raise _refuse_change(self, name)


class GitUnstarted(GitNotRun):
    __slots__ = ("error", "reason", "strerror")

    error: OSError | None
    reason: str
    strerror: str | None

    def __init__(
        self,
        command: str,
        reason: str,
        strerror: str | None = None,
        error: OSError | None = None,
    ) -> None:
        super().__init__(command)
        object.__setattr__(self, "error", error)
        object.__setattr__(self, "reason", reason)
        object.__setattr__(self, "strerror", strerror)


class GitTimedOut(GitNotRun):
    __slots__ = ("seconds",)

    seconds: float

    def __init__(self, command: str, seconds: float) -> None:
        super().__init__(command)
        object.__setattr__(self, "seconds", seconds)


class GitResult(Generic[Output]):
    __slots__ = ("code", "stderr", "stdout")

    code: int
    stdout: Output
    stderr: Output

    def __init__(self, code: int, stdout: Output, stderr: Output) -> None:
        object.__setattr__(self, "code", code)
        object.__setattr__(self, "stdout", stdout)
        object.__setattr__(self, "stderr", stderr)

    def __setattr__(self, name: str, value: object) -> None:
        raise _refuse_change(self, name)

    def __delattr__(self, name: str) -> None:
        raise _refuse_change(self, name)


GitRun = GitResult[bytes] | GitResult[str] | GitUnstarted | GitTimedOut
