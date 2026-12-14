"""What a suite run starts: its argv, where, with which environment, and which values to mask from its output."""

from dataclasses import dataclass, field

from nwcore.examine.suites.timeout import Timeout


@dataclass(frozen=True)
class SuitePlan:
    """The plan of one suite run. The environment and the secrets hold forwarded values, so neither is shown in a repr."""

    name: str
    argv: tuple[str, ...]
    cwd: str
    timeout: Timeout
    environment: tuple[tuple[str, str], ...] = field(repr=False)
    secrets: tuple[str, ...] = field(repr=False)
