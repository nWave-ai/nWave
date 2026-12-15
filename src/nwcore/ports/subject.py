"""The function under test. The adapter calls it with its argument vector, and with its temporary root as a second argument
when it takes one: a one-argument entry point such as main(argv) is called with the argument vector alone.

While it runs, the temporary root is the working directory, so a relative path lands inside the root, and the caller's
working directory is restored afterwards. The subject reads its standard input through sys.stdin, writes through
sys.stdout and sys.stderr, and returns its exit code (None for zero) or raises.
"""

from __future__ import annotations

from typing import Any, Protocol


class Subject(Protocol):
    def __call__(self, *arguments: Any) -> object: ...
