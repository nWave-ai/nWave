"""A probe: the closed ports it uses and the run the caller supplies, which reads those ports and returns facts.

nwcore names the ports and never calls the run. The ports are stored as plain strings, each checked to be a member of
the closed Ports set, so the probe holds no enum member.
"""

from collections.abc import Callable
from dataclasses import dataclass

from nwcore.checks.facts import Facts
from nwcore.checks.ports import Ports


@dataclass(frozen=True)
class Probe:
    ports: tuple[str, ...]
    run: Callable[..., Facts]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "ports", tuple(Ports(port).value for port in self.ports)
        )
