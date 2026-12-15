"""Freeze plain data: mappings become records and lists become tuples; other values pass through unchanged."""

from collections.abc import Mapping

from nwcore.record.record import Record


def freeze(value):
    if value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, Record):
        return value
    if isinstance(value, Mapping):
        return Record((name, freeze(child)) for name, child in value.items())
    if isinstance(value, (list, tuple)):
        return tuple(map(freeze, value))
    return value
