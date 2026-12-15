"""The facts a step's judges read: one fact per declared field, valued when the record admitted it and missing otherwise."""

from collections.abc import Mapping

from nwcore.checks.fact_missing import FactMissing
from nwcore.checks.fact_value import FactValue
from nwcore.checks.facts import Facts


def step_facts(field_names: tuple[str, ...], admitted: Mapping[str, object]) -> Facts:
    return Facts(
        entries=tuple(
            (
                name,
                FactValue(admitted[name])
                if name in admitted
                else FactMissing("the record admitted no value for this field"),
            )
            for name in field_names
        )
    )
