"""The identities a document value holds, in declaration order, walked through its schema."""

from collections.abc import Mapping

from nwcore.domain.schema.unavailable_input import UnavailableInput


def ids(spec, value):
    if not spec.has_ids or value is None or isinstance(value, UnavailableInput):
        return ()
    if spec.kind == "choice":
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value, Mapping)
            and isinstance(value.get(spec.discriminator), str)
            else None
        )
        return ids(alternative, value) if alternative is not None else ()
    if spec.kind == "array":
        if not isinstance(value, (tuple, list)):
            return ()
        return tuple(
            identity for child in value for identity in ids(spec.members[0], child)
        )
    if not isinstance(value, Mapping):
        return ()
    if spec.kind == "table":
        return tuple(
            identity
            for child in value.values()
            for identity in ids(spec.members[0], child)
        )
    return (
        *((value["id"],) if spec.identity and isinstance(value.get("id"), str) else ()),
        *(
            identity
            for name, child_spec in spec.id_children
            if name in value
            for identity in ids(child_spec, value[name])
        ),
    )
