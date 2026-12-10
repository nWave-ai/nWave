"""The command bound the catalog holds: the default seconds a command may run, and the ceiling no declared bound may pass."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.command.declare_bound import declare_bound
from nwcore.domain.rigor.limits_refusal import LimitsRefusal
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class CommandBoundLimit:
    """The default bound and the ceiling, both whole seconds, with the default from one second up to the ceiling."""

    default: int
    ceiling: int

    @classmethod
    def from_section(cls, section: object) -> Built[CommandBoundLimit] | Refused:
        if type(section) is not dict:
            return LimitsRefusal.damaged("the command section is not a JSON object")
        if "bound" not in section:
            return LimitsRefusal.damaged("the key command.bound is missing")
        bound = section["bound"]
        if type(bound) is not dict:
            return LimitsRefusal.damaged(
                "the command.bound section is not a JSON object"
            )
        for key in ("default", "ceiling"):
            if key not in bound:
                return LimitsRefusal.damaged(f"the key command.bound.{key} is missing")
            if type(bound[key]) is not int:
                return LimitsRefusal.damaged(
                    f"command.bound.{key} is not a whole number"
                )
        default, ceiling = bound["default"], bound["ceiling"]
        if not 1 <= default <= ceiling:
            return LimitsRefusal.damaged(
                "command.bound.default is below one or above command.bound.ceiling"
            )
        return Built(cls(default, ceiling))

    def declare(self, seconds: object):
        """The declared seconds when they are a whole number from one up to the ceiling; otherwise the bound's refusal."""
        return declare_bound(seconds, self.ceiling)
