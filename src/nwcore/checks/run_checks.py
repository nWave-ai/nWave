"""The sequencing law of the checks port: run them in the order of their order field, merge their values and warnings,
thread the carry, and stop at the first refusal.

Decisions recorded with the design:
- Ties are decided at run time: run_checks refuses a sequence in which two checks share an order before any check runs.
  Constructing two checks with the same order is allowed; the refusal happens when they are run together.
- A value key that two checks return is refused at the merge that finds the repeat, naming the key and both ids.
- Every refusal is the shared nwcore.result Refused. A check's own refusal is returned unchanged: run_checks reads its
  Refusal only to hand it on.
- A check that raises is not caught: the exception is a defect and reaches the caller.
"""

from nwcore.checks.check import Check
from nwcore.checks.check_context import CheckContext
from nwcore.checks.order_tie_refusal import order_tie_refusal
from nwcore.checks.outcome import Outcome
from nwcore.checks.value_key_collision_refusal import value_key_collision_refusal
from nwcore.result.outcome import Built, Refused


def _first_order_tie(checks: tuple[Check, ...]) -> tuple[int, tuple[str, ...]] | None:
    ids_by_order: dict[int, list[str]] = {}
    for check in checks:
        ids_by_order.setdefault(check.order, []).append(check.id)
    for order in sorted(ids_by_order):
        if len(ids_by_order[order]) > 1:
            return order, tuple(ids_by_order[order])
    return None


def run_checks(
    checks: tuple[Check, ...], context: CheckContext
) -> Built[Outcome] | Refused:
    tie = _first_order_tie(checks)
    if tie is not None:
        return order_tie_refusal(*tie)
    values: list[tuple[str, object]] = []
    setter_of: dict[str, str] = {}
    warnings: list[str] = []
    writes: list[object] = []
    carry = context.carry
    for check in sorted(checks, key=lambda item: item.order):
        result = check.run(CheckContext(facts=context.facts, carry=carry))
        if isinstance(result, Refused):
            return result
        outcome = result.value
        for key, value in outcome.values:
            if key in setter_of:
                return value_key_collision_refusal(key, setter_of[key], check.id)
            setter_of[key] = check.id
            values.append((key, value))
        warnings.extend(outcome.warnings)
        writes.extend(outcome.writes)
        carry = outcome.carry
    return Built(
        Outcome(
            values=tuple(values),
            warnings=tuple(warnings),
            carry=carry,
            writes=tuple(writes),
        )
    )
