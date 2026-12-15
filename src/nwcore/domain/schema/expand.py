"""Expansion of a document value: each fact identity is replaced by the text it names, field by field."""

from nwcore.domain.schema.unavailable_input import UnavailableInput


def expanded(spec, value, facts):
    """Use field meaning, not an F-shaped string, to recover authored values."""
    if value is None or isinstance(value, UnavailableInput):
        return value
    if spec.kind == "text":
        return facts if isinstance(facts, UnavailableInput) else facts[value]
    if spec.kind == "choice":
        return expanded(spec.index[value[spec.discriminator]], value, facts)
    if spec.kind == "record":
        return {
            name: expanded(spec.index[name], child, facts)
            if name in spec.index
            else child
            for name, child in value.items()
        }
    if spec.kind == "table":
        return {
            name: expanded(spec.members[0], child, facts)
            for name, child in value.items()
        }
    if spec.kind == "array":
        return tuple(expanded(spec.members[0], child, facts) for child in value)
    return value
