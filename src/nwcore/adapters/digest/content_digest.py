"""Digests of approved bytes: the digest of a set of files, and the prefix of each file an approval may grow past.

Pure over (path, bytes or None) pairs. An approval records these digests; a later check compares them with the current bytes.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

from nwcore.domain.journal.journal_digest import digest_of


def content_digest(files):
    """Digest of approved oracle bytes: (path, bytes or None) pairs, each path sorted."""
    lines = (
        json.dumps([path, "missing" if data is None else digest_of(data)])
        for path, data in sorted(files, key=lambda pair: pair[0])
    )
    return digest_of("\n".join(lines).encode("utf-8"))


def prefix_record(files):
    """The approved length and digest of each declared file's bytes, or None when any is absent.

    An oracle approval records this beside its whole-file digest, so that a later change which only
    appends to the declared files can be accepted: the approved bytes must remain a prefix of the
    current ones, which is digest(current[:length]) == recorded digest.
    """
    if any(data is None for _, data in files):
        return None
    return {
        path: {"length": len(data), "digest": digest_of(data)} for path, data in files
    }


def prefix_holds(prefix, files):
    """True when the record carries prefixes and every declared file's approved prefix still holds
    in the current bytes, over the same set of declared files. A record without prefixes never
    holds: it keeps the whole-file rule."""
    if not isinstance(prefix, Mapping):
        return False
    current = dict(files)
    if set(current) != set(prefix):
        return False
    for path, info in prefix.items():
        data = current[path]
        length = info.get("length") if isinstance(info, Mapping) else None
        if data is None or not isinstance(length, int) or not 0 <= length <= len(data):
            return False
        if digest_of(data[:length]) != info.get("digest"):
            return False
    return True
