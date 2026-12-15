"""The constructors of the schema algebra: each builds one frozen Spec of a kind."""

from nwcore.domain.schema.required_error import RequiredError
from nwcore.domain.schema.spec import Spec


def enum(*values):
    return Spec("enum", values)


def array(item, minimum=0):
    return Spec(
        "array", (item,), minimum=minimum, required_error=RequiredError.PartInvalid
    )


def mapping(value):
    return Spec("map", (value,), required_error=RequiredError.PartInvalid)


def record(
    required=(),
    identity="",
    *,
    required_error=RequiredError.MissingFact,
    links=(),
    **members,
):
    return Spec(
        "record",
        tuple(members.items()),
        tuple(required),
        identity,
        required_error=required_error,
        links=tuple(links),
    )


def choice(*, discriminator="kind", **alternatives):
    return Spec("choice", tuple(alternatives.items()), discriminator=discriminator)


def table(item, key="S", *, total=False, key_shape=""):
    return Spec("table", (item,), key_reference=key, key_shape=key_shape, total=total)
