"""Projection of producer outcomes onto a document value: each unavailable field stands in for its own value."""

from collections.abc import Mapping

from nwcore.domain.schema.inspected_fields import InspectedFields
from nwcore.domain.schema.unavailable_input import UnavailableInput


def field_units(spec, value, path, problems):
    """Project cached producer outcomes, reusing every unaffected immutable subtree."""
    problem = problems.get(path)
    if problem is not None:
        return UnavailableInput(problem)
    if not any(
        name.startswith(path + ".") or name.startswith(path + "[") for name in problems
    ):
        return value
    if spec is not None and spec.kind == "choice":
        alternative = spec.index.get(value.get(spec.discriminator))
        return field_units(alternative, value, path, problems)
    if isinstance(value, (tuple, list)):
        child_spec = spec.members[0] if spec is not None else None
        return tuple(
            field_units(child_spec, child, f"{path}[{index}]", problems)
            for index, child in enumerate(value)
        )
    if isinstance(value, Mapping):

        def child_spec(name):
            if spec is None:
                return None
            return spec.members[0] if spec.kind == "table" else spec.index.get(name)

        absent = (
            (*spec.required_fields, *(("id",) if spec.identity else ()))
            if spec is not None and spec.kind == "record"
            else tuple(
                name[len(path) + 1 :]
                for name in problems
                if name.startswith(path + ".")
                and "." not in name[len(path) + 1 :]
                and "[" not in name[len(path) + 1 :]
            )
        )
        return InspectedFields(
            (
                *(
                    (
                        name,
                        field_units(
                            child_spec(name), child, path + "." + name, problems
                        ),
                    )
                    for name, child in value.items()
                ),
                *(
                    (name, UnavailableInput(problems[path + "." + name]))
                    for name in absent
                    if name not in value and path + "." + name in problems
                ),
            )
        )
    return value
