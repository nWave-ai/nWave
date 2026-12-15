"""A path index: exact path prefixes factored once, each path listed under its prefix with its label.

The stored path values are never normalised; the index only groups them.
"""

from __future__ import annotations

from itertools import groupby

from nwcore.text.inline_code import inline


def _path_prefix(row):
    prefix, separator, _ = row[1].rpartition("/")
    return prefix + separator


def _path_group(prefix, rows):
    full = "".join(label + " " + inline(path) + "\n" for label, path in rows)
    if prefix and len(rows) > 1:
        scoped = (
            "Path prefix "
            + inline(prefix)
            + ":\n"
            + "".join(
                "  " + label + " " + inline(path[len(prefix) :]) + "\n"
                for label, path in rows
            )
        )
        return (
            scoped if len(scoped.encode("utf-8")) < len(full.encode("utf-8")) else full
        )
    return full


def path_index(rows):
    """Factor exact path prefixes; no normalization of stored path values."""
    return (
        "".join(
            _path_group(prefix, tuple(group))
            for prefix, group in groupby(sorted(rows, key=_path_prefix), _path_prefix)
        )
        or "None.\n"
    )
