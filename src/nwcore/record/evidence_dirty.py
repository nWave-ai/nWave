"""Whether a status listing shows a change outside the feature folder."""

from __future__ import annotations


def evidence_dirty(status_entries, destinations):
    """True when a changed path outside ignored paths and the feature directory exists.

    The feature directory's documents, drafts and run records are written by the tooling itself, so they
    never change the reviewed candidate.
    """
    prefix = destinations.rstrip("/") + "/"
    return any(
        code != "!!" and not path.startswith(prefix) for code, path in status_entries
    )
