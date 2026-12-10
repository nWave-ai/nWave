"""The time bound of a command: the seconds its command may run, and the refusal words.

The bound limits the command's own running time. The wait for a place in the shared test queue is not counted in it:
the queue's clock starts when the command gets its place (measured on the queue of this account).
The default and the ceiling are the limits catalog's (nwcore.domain.rigor.command_bound_limit) and arrive here as a
value: this module holds no number. The decision whether a declared value is a whole number within the ceiling is
nwcore's (CommandBoundLimit.declare); this module words the refusal the tool raises.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.command.bound_problem import BoundProblem
from nwcore.command.bound_refusal import BoundRefusal
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit
    from nwexpress.domain.field import Field


class CommandBound:
    @classmethod
    def resolve(
        cls,
        field: Field,
        values: dict[str, Any],
        configured: int,
        limit: CommandBoundLimit,
    ) -> int:
        """The bound of a command: the seconds a schema field declares for it (an older schema), else the configured bound."""
        if field.bound is None or values.get(field.bound) is None:
            return configured
        return cls.declared(values[field.bound], field.bound, limit)

    @classmethod
    def declared(
        cls, seconds: object, field_name: str, limit: CommandBoundLimit
    ) -> int:
        """The declared seconds, when they are a whole number from 1 up to the ceiling; otherwise a refusal."""
        decided = limit.declare(seconds)
        if isinstance(decided, BoundRefusal):
            raise cls._refusal(decided, field_name, limit)
        return decided

    @classmethod
    def _refusal(
        cls, refusal: BoundRefusal, field_name: str, limit: CommandBoundLimit
    ) -> Refusal:
        if refusal.problem == BoundProblem.ABOVE_CEILING:
            return Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what=f"'{field_name}' is {refusal.seconds} seconds, above the ceiling of {limit.ceiling} seconds",
                why="a command may hold its place in the shared test queue for at most the ceiling, so one record cannot hold the box for longer",
                how=f"declare at most {limit.ceiling} seconds, or make the command faster",
                field=field_name,
                fault=Fault.VALUE,
            )
        return Refusal(
            refusal_id=RefusalId.PART_INVALID,
            what=f"'{field_name}' must be a whole number of seconds of at least 1, got {refusal.seconds!r}",
            why="the bound is the time the command may run; a bound that is not a positive whole number of seconds cannot be enforced",
            how=f"declare the seconds as a whole number, for example --{field_name} {limit.default}",
            field=field_name,
            fault=Fault.VALUE,
        )
