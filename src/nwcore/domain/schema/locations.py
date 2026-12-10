"""The locations of the identities a document value declares: each identity with the owner and path it appears at."""

from collections.abc import Mapping

from nwcore.domain.schema.check import id_defects


def record_locations(rules, spec, value, path, owner=""):
    if not spec.has_ids or value is None:
        return ()
    if spec.kind == "choice":
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value, Mapping)
            and isinstance(value.get(spec.discriminator), str)
            else None
        )
        return (
            record_locations(rules, alternative, value, path, owner)
            if alternative
            else ()
        )
    if spec.kind == "array":
        return tuple(
            location
            for index, child in enumerate(
                value if isinstance(value, (tuple, list)) else ()
            )
            for location in record_locations(
                rules, spec.members[0], child, f"{path}[{index}]", path
            )
        )
    if not isinstance(value, Mapping):
        return ()
    if spec.kind == "table":
        return tuple(
            location
            for name, child in value.items()
            for location in record_locations(
                rules, spec.members[0], child, path + "." + name
            )
        )
    identity = value.get("id")
    identified = (
        spec.identity
        and isinstance(identity, str)
        and not id_defects(rules, spec.identity, identity, path)
    )
    stem = owner + "." + identity if identified else path
    return (
        *(((identity, owner or path, path),) if identified else ()),
        *(
            location
            for name, child_spec in spec.id_children
            if name in value
            for location in record_locations(
                rules, child_spec, value[name], stem + "." + name
            )
        ),
    )
