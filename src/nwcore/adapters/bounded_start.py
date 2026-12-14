"""How one process is to be started: what it runs, from where, with which environment, within which time."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True)
class BoundedStart:
    """The start of one process. ``placement`` is how the program starts (``executable``, ``pass_fds``), as subprocess takes
    it; ``stdin`` is the descriptor the process reads, None to inherit the caller's. ``environment`` may hold forwarded
    values, so it is not shown in a repr."""

    argv: Sequence[str]
    cwd: str
    environment: Mapping[str, str] = field(repr=False)
    seconds: int
    stdin: int | None = None
    placement: Mapping[str, object] = field(default_factory=dict)
