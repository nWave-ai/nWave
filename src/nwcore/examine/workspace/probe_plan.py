"""What a probe runs, from where, with which environment."""

from dataclasses import dataclass, field

from nwcore.examine.suites.timeout import Timeout


@dataclass(frozen=True)
class ProbePlan:
    """What a probe runs: its argv, its working directory, its environment, the declared file it starts, the declared
    command it is a probe of and the time the command may run."""

    argv: tuple[str, ...]
    cwd: str
    environment: tuple[tuple[str, str], ...]
    candidate: str
    executable: str | None = None
    remedy: str = ""
    name: str = ""
    timeout: Timeout = field(default_factory=lambda: Timeout(Timeout.COMMAND_DEFAULT))
