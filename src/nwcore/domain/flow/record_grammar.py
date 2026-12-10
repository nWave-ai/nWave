"""The grammar of a [[record]] table: its root kinds and their keys, and the node kinds a member, item or alternative may take.

A root is one of record, enum, array or table; a record root names its members, and a member is a node. A node is text, an
enum with its values, an array or a table of one item node, or a reference to a declared record by its id ('of'). A record is
never nested inside another record in the same table: a nested record is a reference to a [[record]] row.
"""

from __future__ import annotations

import re


ROOT_KINDS = ("record", "enum", "array", "table")
NODE_KINDS = ("text", "enum", "array", "table", "record", "map")
ROOT_KEYS = {
    "record": frozenset({"id", "kind", "members", "required", "identity", "exclusive"}),
    "enum": frozenset({"id", "kind", "values"}),
    "array": frozenset({"id", "kind", "item", "minimum"}),
    "table": frozenset({"id", "kind", "item", "key", "total"}),
}
NODE_KEYS = {
    "text": frozenset({"kind"}),
    "enum": frozenset({"kind", "values"}),
    "array": frozenset({"kind", "item", "minimum"}),
    "table": frozenset({"kind", "item", "key", "total"}),
    "record": frozenset({"kind", "of"}),
    "map": frozenset({"kind", "value"}),
}
IDENTITY_PATTERN = re.compile(r"[A-Z]+")
