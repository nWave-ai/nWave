"""One flag of a lane command: its value, or the defect that says it is absent or not a valid lane input.

The caller decides validity and passes it in as a bool, so the check holds no predicate.
"""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.problem import problem
from nwcore.result.checks import checked


@refused_by_value
def flag(flags: dict, name: str, valid: bool):
    values = exact(flags, dict, "flag", "flags")
    key = exact_text(name, "flag", "name")
    is_valid = exact(valid, bool, "flag", "valid")
    value = values.get(key)
    option = "--" + key.replace("_", "-")
    return checked(
        value,
        (
            problem(
                "MissingFact",
                option,
                "The required flag is absent.",
                "Supply " + option + ".",
            ),
        )
        if value is None
        else ()
        if is_valid
        else (
            problem(
                "PartInvalid",
                option,
                "The supplied value cannot identify this lane input.",
                "Supply a valid " + option + " value.",
            ),
        ),
    )
