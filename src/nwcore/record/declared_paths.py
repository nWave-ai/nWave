"""The paths one slice declares in its design record."""

from __future__ import annotations

from collections.abc import Mapping


def declared_paths(own):
    """The oracle, supports and target paths one slice declares in its design record."""
    if not isinstance(own, Mapping):
        return ()
    supports = own.get("supports") or ()
    targets = own.get("targets") or ()
    return (
        *(
            path
            for path in (own.get("oracle"), *supports, own.get("mutants"))
            if isinstance(path, str)
        ),
        *(
            row["path"]
            for row in targets
            if isinstance(row, Mapping) and isinstance(row.get("path"), str)
        ),
    )
