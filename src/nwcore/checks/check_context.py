"""What a check receives when it runs: the facts the caller gave the run and the carry handed on by the check before it."""

from dataclasses import dataclass, field

from nwcore.checks.carry import Carry
from nwcore.checks.facts import Facts


@dataclass(frozen=True)
class CheckContext:
    facts: Facts = field(default_factory=Facts)
    carry: Carry = field(default_factory=Carry)
