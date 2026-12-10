"""The content of a document value: its fields without identities, absent fields dropped, compared by meaning."""

from collections.abc import Mapping

from nwcore.record.empty import EMPTY


def content_of(value):
    if value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, Mapping):
        return {
            name: content_of(child)
            for name, child in value.items()
            if name != "id" and child not in (None, (), [], EMPTY)
        }
    if isinstance(value, (tuple, list)):
        return tuple(map(content_of, value))
    return value
