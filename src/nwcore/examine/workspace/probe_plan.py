"""What a probe runs, from where, with which environment."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProbePlan:
    """What a probe runs: its argv, its working directory, its environment, and the declared file it starts."""

    argv: tuple[str, ...]
    cwd: str
    environment: tuple[tuple[str, str], ...]
    candidate: str
    executable: str | None = None
    remedy: str = ""
