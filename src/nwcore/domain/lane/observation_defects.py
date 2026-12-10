"""The defects the shell's observations already hold, found in every nested value of the observation."""

from collections.abc import Mapping

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused


@refused_by_value
def observation_defects(observed: dict) -> tuple[Defect, ...]:
    return _defects_in(exact(observed, dict, "observation_defects", "observed"))


def _defects_in(value: object) -> tuple[Defect, ...]:
    if isinstance(value, UnavailableInput):
        return (value.defect,)
    if isinstance(value, Refused):
        return value.defects
    if isinstance(value, Defect):
        return (value,)
    children = (
        value.values()
        if isinstance(value, Mapping)
        else value
        if isinstance(value, (tuple, list))
        else ()
    )
    return tuple(defect for child in children for defect in _defects_in(child))
