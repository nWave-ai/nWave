"""The first unavailable input a value holds, searched through its children."""

from collections.abc import Mapping

from nwcore.domain.schema.unavailable_input import UnavailableInput


def unavailable(value):
    if isinstance(value, UnavailableInput):
        return value
    children = (
        value.values()
        if isinstance(value, Mapping)
        else value
        if isinstance(value, (tuple, list))
        else ()
    )
    return next(
        (missing for child in children if (missing := unavailable(child)) is not None),
        None,
    )
