"""The walk over a schema: every path a document value can address, in declaration order."""


def schema_paths(spec, path=""):
    own = (path,) if path else ()
    if spec.kind == "array":
        return (*own, *schema_paths(spec.members[0], path + "[]"))
    if spec.kind == "table":
        return (
            *own,
            *schema_paths(
                spec.members[0], path + "." + (spec.key_reference or spec.key_shape)
            ),
        )
    if spec.kind == "choice":
        return (
            *own,
            path + "." + spec.discriminator,
            *(
                child_path
                for _, alternative in spec.members
                for child_path in schema_paths(alternative, path)
            ),
        )
    if spec.kind == "record":
        return (
            *own,
            *((path + ".id",) if spec.identity else ()),
            *(
                child_path
                for name, child in spec.members
                for child_path in schema_paths(child, (path + "." + name).lstrip("."))
            ),
        )
    return own
