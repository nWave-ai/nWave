"""The readable layout of plain data: two spaces per level, sorted members, empty collections inline.

The stdlib still escapes strings; the layout itself is written here, directly.
"""

import json
from collections.abc import Mapping


def layout_text(value) -> str:
    return _layout(value, "")


def _layout(value, indent: str) -> str:
    if isinstance(value, str):
        return json.encoder.encode_basestring(value)
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    nested = indent + "  "
    if isinstance(value, (tuple, list)):
        if not value:
            return "[]"
        return (
            "[\n"
            + ",\n".join(nested + _layout(child, nested) for child in value)
            + "\n"
            + indent
            + "]"
        )
    if isinstance(value, Mapping):
        entries = sorted(value.items())
        if not entries:
            return "{}"
        return (
            "{\n"
            + ",\n".join(
                nested
                + json.encoder.encode_basestring(name)
                + ": "
                + _layout(child, nested)
                for name, child in entries
            )
            + "\n"
            + indent
            + "}"
        )
    return json.dumps(value, ensure_ascii=False)
